"""通过 Images API 生成一张图片，参考图按上传顺序发送。"""

import base64
import json
import uuid
from contextlib import ExitStack
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, Literal, Self

import httpx
from PIL import Image

from app.core.config import settings
from app.services.sub2api import _error, read_image, sub2api_settings

MAX_IMAGE_RESPONSE_BYTES = 70_000_000

ImageQuality = Literal["auto", "low", "medium", "high", "xhigh", "max"]
ImageFormat = Literal["png", "jpeg", "webp"]
ImageComplexity = Literal["low", "medium", "high"]


def _canvas_size(dimensions: tuple[int, int] | None) -> str:
    if dimensions is None:
        return "1024x1024"

    # 网关要求边长为 16 的倍数，长宽比不超过 3。先匹配首图比例，再选接近百万像素的画布。
    width, height = dimensions
    ratio = min(3, max(width, height) / min(width, height))
    pairs = ((round(short * ratio), short) for short in range(30, 91))
    long, short = min(
        ((a, b) for a, b in pairs if 655_360 <= a * b * 256 <= 2_097_152),
        key=lambda pair: (
            abs(pair[0] / pair[1] - ratio),
            abs(pair[0] * pair[1] - 4096),
        ),
    )
    w, h = (long, short) if width >= height else (short, long)
    return f"{w * 16}x{h * 16}"


def _encode_image(data: bytes, output_format: ImageFormat) -> bytes:
    """上游可能忽略输出格式。格式一致时保留原文件，否则在本地转码，避免重复生图。"""
    with Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
        if image.format == output_format.upper():
            image.verify()
            return data

        buffer = BytesIO()
        if output_format == "jpeg":
            # JPEG 没有透明通道，使用白色衬底，避免透明区域变黑。
            rgba = image.convert("RGBA")
            rgb = Image.new("RGB", image.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
            rgb.save(buffer, format="JPEG", quality=95)
        elif output_format == "webp":
            image.save(buffer, format="WEBP", lossless=True)
        else:
            image.save(buffer, format="PNG")
        return buffer.getvalue()


@dataclass(frozen=True)
class ImageAPI:
    base_url: str
    model: str
    key: str = field(repr=False)

    @classmethod
    def sub2api(cls) -> Self:
        base, key = sub2api_settings()
        return cls(base, settings.SUB2API_IMAGE_MODEL, key)

    @classmethod
    def openai(cls, *, key: str, model: str = "gpt-image-2.6-sunburst") -> Self:
        """仅保留显式调用方式，项目不读取 OpenAI 密钥，也不自动切换服务商。"""
        return cls("https://api.openai.com/v1", model, key)

    def generate(
        self,
        *,
        prompt: str,
        references: list[Path],
        size: str,
        quality: ImageQuality = "high",
        output_format: ImageFormat = "png",
        complexity: ImageComplexity | None = None,
    ) -> bytes:
        fields = {
            "model": self.model,
            "prompt": prompt,
            "n": 1,
            "size": size,
            "quality": quality,
            "output_format": output_format,
        }
        if complexity is not None:
            fields["complexity"] = complexity
        headers = {
            "Authorization": f"Bearer {self.key}",
            "X-Client-Request-Id": uuid.uuid4().hex,
        }
        try:
            with ExitStack() as stack:
                client = stack.enter_context(
                    httpx.Client(
                        headers=headers,
                        trust_env=False,
                        follow_redirects=False,
                        timeout=600,
                    )
                )
                if references:
                    files = [
                        ("image[]", (path.name, stack.enter_context(path.open("rb"))))
                        for path in references
                    ]
                    stream = client.stream(
                        "POST",
                        self.base_url + "/images/edits",
                        data=fields,
                        files=files,
                    )
                else:
                    stream = client.stream(
                        "POST", self.base_url + "/images/generations", json=fields
                    )

                with stream as response:
                    response.raise_for_status()
                    raw = bytearray()
                    for chunk in response.iter_bytes():
                        raw.extend(chunk)
                        if len(raw) > MAX_IMAGE_RESPONSE_BYTES:
                            raise _error(
                                502, "IMAGE_OUTPUT_INVALID", "生图响应超过大小限制"
                            )
            result = json.loads(raw)
            (item,) = result["data"]
            data = base64.b64decode(item["b64_json"], validate=True)
            return _encode_image(data, output_format)
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in {429, 503}:
                raise _error(
                    503, "IMAGE_SERVICE_BUSY", "生图服务繁忙或额度受限"
                ) from None
            if status in {401, 403}:
                raise _error(
                    502, "IMAGE_AUTH_FAILED", "生图模型认证或权限不足"
                ) from None
            raise _error(502, "IMAGE_REQUEST_FAILED", "上游生图请求失败") from None
        except httpx.RequestError:
            # 连接中断时上游可能已计费，禁止自动重试。
            raise _error(
                504, "IMAGE_REQUEST_UNKNOWN", "生图连接中断或超时，未自动重试"
            ) from None
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            SyntaxError,
            Image.DecompressionBombError,
        ):
            raise _error(
                502, "IMAGE_OUTPUT_INVALID", "生图服务未返回有效的图片"
            ) from None


def generate_image(
    *,
    prompt: str,
    images: list[BinaryIO],
    directory: Path,
    size: str | None = None,
    quality: ImageQuality = "high",
    output_format: ImageFormat = "png",
    complexity: ImageComplexity | None = None,
) -> Path:
    api = ImageAPI.sub2api()
    references = []
    first_size = None
    for number, source in enumerate(images, start=1):
        data, mime, dimensions = read_image(source)
        if number == 1:
            first_size = dimensions
        extension = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[
            mime
        ]
        path = directory / f"reference-{number}.{extension}"
        path.write_bytes(data)
        references.append(path)

    result = api.generate(
        prompt=prompt,
        references=references,
        size=size or _canvas_size(first_size),
        quality=quality,
        output_format=output_format,
        complexity=complexity,
    )
    output = directory / f"generated.{output_format}"
    output.write_bytes(result)
    return output
