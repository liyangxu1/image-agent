from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse

from app.services.images_generate import (
    ImageComplexity,
    ImageFormat,
    ImageQuality,
    generate_image,
)

router = APIRouter(tags=["images"])


def _image_directory() -> Iterator[Path]:
    # 每个请求独立存放参考图和生成图，文件发送完成后再清理。
    with TemporaryDirectory(prefix="image-agent-generate-") as directory:
        yield Path(directory)


@router.post(
    "/images_generate",
    summary="根据提示词和可选参考图生成图片",
    response_class=FileResponse,
    responses={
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
    },
)
def images_generate(
    prompt: Annotated[str, Form(pattern=r"\S", description="生图提示词，原文发送")],
    directory: Annotated[Path, Depends(_image_directory)],
    image: Annotated[
        list[UploadFile] | None,
        File(max_length=8, description="可选的 1–8 张参考图，同名字段按上传顺序传入"),
    ] = None,
    size: Annotated[
        str | None,
        Form(
            pattern=r"^(auto|[1-9][0-9]*x[1-9][0-9]*)$",
            description="图片尺寸。可填 1536x1024 等宽x高，传 auto 由模型选择。省略时无图默认方图，有图按首图比例。",
        ),
    ] = None,
    quality: Annotated[
        ImageQuality, Form(description="图片质量，控制渲染精细度，默认 high。")
    ] = "high",
    output_format: Annotated[
        ImageFormat, Form(description="输出格式，可选 png、jpeg 或 webp，默认 png。")
    ] = "png",
    complexity: Annotated[
        ImageComplexity | None,
        Form(
            description="生成前的规划复杂度，可选 low、medium 或 high，省略时使用模型默认值。"
        ),
    ] = None,
) -> FileResponse:
    """根据提示词和 0–8 张参考图生成一张图片。仅开放标为必填或选填的参数。

    | 参数 | 作用 | OpenAI | Sub2API | 当前项目 |
    | --- | --- | --- | --- | --- |
    | `prompt` | 提示词 | ✅ | ✅ | 必填 |
    | `image` | 参考图 | ✅ | ✅ | 选填，0–8 张 |
    | `model` | 生图模型 | ✅ | ✅ | 服务端固定 |
    | `size` | 图片尺寸 | ✅ | ✅ | 选填，省略时自动计算 |
    | `quality` | 图片质量 | ✅ | ✅ | 选填，默认 high |
    | `n` | 生成数量 | ✅ | ✅ | 固定 1 |
    | `background` | 背景模式 | ✅ | ✅ | 未开放 |
    | `output_format` | 输出格式 | ✅ | ✅ | 选填，默认 png |
    | `output_compression` | 压缩率 | ✅ | ✅ | 未开放 |
    | `mask` | 局部重绘蒙版 | ✅ | ✅ | 未开放 |
    | `markup` | 图片标记引导 | ✅ | ✅ | 未开放 |
    | `complexity` | 生成前的规划复杂度 | ✅ | ✅ | 选填，默认由模型决定 |
    | `moderation` | 内容审核级别 | ✅ | ✅ | 未开放 |
    | `stream` | 流式输出 | ✅ | ✅ | 未开放 |
    | `partial_images` | 中间预览图数量 | ✅ | ✅ | 未开放 |
    | `input_fidelity` | 参考图保真度 | 旧模型参数 | 可转发 | 未开放 |
    | `style` | 风格控制 | 旧模型参数 | 可转发 | 未开放 |
    | `response_format` | 响应数据格式 | 旧模型参数 | 部分兼容 | 未开放 |
    | `previous_request_id` | 连续编辑上次结果 | ✅ | 未完整适配 | 未开放 |
    | `encrypted_edit_state` | 延续图片编辑状态 | ✅ | 未完整适配 | 未开放 |
    | `store` | 保存编辑状态 | ✅ | 未完整适配 | 未开放 |
    """
    path = generate_image(
        prompt=prompt,
        images=[item.file for item in image or []],
        directory=directory,
        size=size,
        quality=quality,
        output_format=output_format,
        complexity=complexity,
    )
    return FileResponse(
        path,
        media_type=f"image/{output_format}",
        filename=path.name,
        headers={"Cache-Control": "no-store"},
    )
