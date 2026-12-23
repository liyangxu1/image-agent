"""通过 Sub2API 的 Responses 接口处理文本和参考图。"""

import base64
import json
import logging
import uuid
import warnings
from http.client import HTTPException as HTTPTransportError
from io import BytesIO
from pathlib import Path
from typing import BinaryIO
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from fastapi import HTTPException
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 15_000_000
MAX_RESPONSE_BYTES = 2_000_000


class ReferenceDescription(BaseModel):
    """网关内部的结构化输出。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reference_prompt: str = Field(min_length=1)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def sub2api_settings() -> tuple[str, str]:
    base = settings.SUB2API_BASE_URL.strip().rstrip("/")
    key = settings.SUB2API_API_KEY.get_secret_value().strip()
    try:
        address = urlsplit(base)
        valid = (
            address.scheme in {"http", "https"}
            and address.hostname
            and address.port != 0
            and address.username is None
            and not address.query
            and not address.fragment
            and not any(c.isspace() for c in base)
        )
    except ValueError:
        valid = False
    if not valid or not key:
        raise _error(503, "SUB2API_NOT_CONFIGURED", "请检查服务端 Sub2API 地址及密钥")
    return base, key


def read_image(source: BinaryIO) -> tuple[bytes, str, tuple[int, int]]:
    """读取参考图原始文件、实际媒体类型及按拍摄方向显示的宽高。"""
    data = source.read(MAX_IMAGE_BYTES + 1)
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise _error(413, "IMAGE_SIZE_INVALID", "参考图须非空且不超过 15 MB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as picture:
                if getattr(picture, "n_frames", 1) != 1:
                    raise _error(422, "INVALID_IMAGE", "参考图须为单帧图片")
                mime = Image.MIME[picture.format]
                picture.verify()
            with Image.open(BytesIO(data)) as picture:
                picture.load()
                width, height = picture.size
                if picture.getexif().get(274) in {5, 6, 7, 8}:
                    width, height = height, width
    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise _error(
            422, "INVALID_IMAGE", "请提供有效的 PNG、JPEG 或 WEBP 参考图"
        ) from None
    return data, mime, (width, height)


def image_input(source: BinaryIO) -> dict[str, str]:
    """将参考图文件转换为 Responses 接口的图片输入。"""
    data, mime, _ = read_image(source)
    return {
        "type": "input_image",
        "detail": "high",
        "image_url": f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}",
    }


def _parse_response[T: BaseModel](raw: bytes, output_type: type[T]) -> T:
    if len(raw) > MAX_RESPONSE_BYTES:
        raise _error(502, "MODEL_OUTPUT_INVALID", "模型响应超过大小限制")
    try:
        result = json.loads(raw)
        if result.get("status") != "completed":
            raise _error(502, "MODEL_OUTPUT_INCOMPLETE", "模型输出未完成")
        texts = []
        for item in result["output"]:
            for part in item.get("content", []):
                if part.get("type") == "refusal":
                    raise _error(502, "MODEL_REFUSAL", "模型拒绝分析该内容")
                if part.get("type") == "output_text":
                    texts.append(part["text"])
        return output_type.model_validate_json("".join(texts))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise _error(
            502, "MODEL_OUTPUT_INVALID", "模型未返回符合结构的分析结果"
        ) from None


def analyze_image[T: BaseModel = ReferenceDescription](
    *,
    image: Path,
    prompt: str,
    model: str,
    extra_prompt: str | None = None,
    output_type: type[T] = ReferenceDescription,
) -> T:
    """固定规则放在指令中，附加要求和参考图作为同一次调用的用户输入。"""
    with image.open("rb") as source:
        content = [image_input(source)]
    if extra_prompt and extra_prompt.strip():
        content.append({"type": "input_text", "text": extra_prompt.strip()})
    return request_structured(
        instructions=prompt, model=model, content=content, output_type=output_type
    )


def request_structured[T: BaseModel](
    *,
    instructions: str,
    model: str,
    content: list[dict[str, str]],
    output_type: type[T],
) -> T:
    """按指定结构返回模型结果，输入资料与执行指令分别传递。"""
    if not model.strip() or not instructions.strip():
        raise _error(422, "INVALID_MODEL_INPUT", "模型和提示词不能为空")
    base, key = sub2api_settings()
    payload = {
        "model": model.strip(),
        "store": False,
        "instructions": instructions,
        "input": [{"role": "user", "content": content}],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "scene_reference_description"
                if output_type is ReferenceDescription
                else output_type.__name__,
                "strict": True,
                "schema": output_type.model_json_schema(),
            }
        },
        "max_output_tokens": 6000,
    }
    request_id = uuid.uuid4().hex
    request = Request(
        base + "/responses",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
            "x-openai-actor-authorization": "local-image-extension",
            "X-Client-Request-Id": request_id,
        },
    )
    # 局域网网关直连，禁止代理和跳转转发凭据及图片。
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=180) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        # 仅记录状态码和本地请求编号，不透传上游错误正文。
        logger.warning(
            "Sub2API 分析请求失败，状态码=%s，请求编号=%s", exc.code, request_id
        )
        if exc.code == 503:
            raise _error(
                503, "MODEL_OVERLOADED", "上游分析模型繁忙，请稍后重试"
            ) from None
        if exc.code == 429:
            raise _error(
                503, "MODEL_RATE_OR_QUOTA_LIMIT", "模型服务触发频率或额度限制"
            ) from None
        if exc.code in {401, 403}:
            raise _error(
                502, "MODEL_AUTH_FAILED", "模型服务认证或权限不足，请检查本地配置"
            ) from None
        raise _error(
            502, "MODEL_REQUEST_FAILED", "模型请求失败，请检查模型及请求配置"
        ) from None
    except (OSError, HTTPTransportError):
        logger.warning("Sub2API 连接中断，请求编号=%s", request_id)
        raise _error(502, "MODEL_UNAVAILABLE", "模型服务无法连接或超时") from None
    return _parse_response(raw, output_type)
