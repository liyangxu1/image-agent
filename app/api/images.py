"""图片接口共用的上传校验、生图参数和文件响应。"""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, BinaryIO

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from app.services.images_generate import (
    ImageComplexity,
    ImageFormat,
    ImageQuality,
    generate_image,
)
from app.services.sub2api import MAX_IMAGE_BYTES

IMAGE_RESPONSES = {
    200: {
        "content": {
            media_type: {"schema": {"type": "string", "format": "binary"}}
            for media_type in ("image/png", "image/jpeg", "image/webp")
        },
        "description": "按 output_format 返回一张 PNG、JPEG 或 WebP 图片",
    },
    413: {"description": "单张参考图为空或超过 15 MB"},
    422: {"description": "提示词、生图参数、参考图数量或格式无效"},
    502: {"description": "生图调用失败或返回图片无效"},
    503: {"description": "生图服务未配置、繁忙或额度受限"},
    504: {"description": "上游连接中断或超时，未自动重试"},
}


ImageFile = Annotated[
    UploadFile, File(description="一张 PNG、JPEG 或 WebP 参考图，最大 15 MB")
]


async def single_image_file(request: Request, image: ImageFile) -> BinaryIO:
    # 单值文件参数默认只取最后一个，显式拒绝同名重复上传。
    form = await request.form()
    if len(form.getlist("image")) != 1:
        raise HTTPException(
            422, detail={"code": "INVALID_IMAGE_COUNT", "message": "请只上传一张参考图"}
        )
    if image.size is not None and not 0 < image.size <= MAX_IMAGE_BYTES:
        raise HTTPException(
            413,
            detail={
                "code": "IMAGE_SIZE_INVALID",
                "message": "参考图须非空且不超过 15 MB",
            },
        )
    return image.file


def _image_directory() -> Iterator[Path]:
    # 每个请求独立存放参考图和生成图，文件发送完成后再清理。
    with TemporaryDirectory(prefix="image-agent-generate-") as directory:
        yield Path(directory)


@dataclass
class ImageOutput:
    directory: Annotated[Path, Depends(_image_directory)]
    size: Annotated[
        str | None,
        Form(
            pattern=r"^(auto|[1-9][0-9]*x[1-9][0-9]*)$",
            description="图片尺寸。可填 1536x1024 等宽x高，传 auto 由模型选择。省略时无图默认方图，有图按首图比例。",
        ),
    ] = None
    quality: Annotated[
        ImageQuality, Form(description="图片质量，控制渲染精细度，默认 high。")
    ] = "high"
    output_format: Annotated[
        ImageFormat, Form(description="输出格式，可选 png、jpeg 或 webp，默认 png。")
    ] = "png"
    complexity: Annotated[
        ImageComplexity | None,
        Form(
            description="生成前的规划复杂度，可选 low、medium 或 high，省略时使用模型默认值。"
        ),
    ] = None

    def generate(self, *, prompt: str, images: list[BinaryIO]) -> FileResponse:
        path = generate_image(
            prompt=prompt,
            images=images,
            directory=self.directory,
            size=self.size,
            quality=self.quality,
            output_format=self.output_format,
            complexity=self.complexity,
        )
        return FileResponse(
            path,
            media_type=f"image/{self.output_format}",
            filename=path.name,
            headers={"Cache-Control": "no-store"},
        )
