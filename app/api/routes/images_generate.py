from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse

from app.api.images import IMAGE_RESPONSES, ImageOutput

router = APIRouter(tags=["images"])


@router.post(
    "/images_generate",
    summary="根据提示词和可选参考图生成图片",
    response_class=FileResponse,
    responses=IMAGE_RESPONSES,
)
def images_generate(
    prompt: Annotated[str, Form(pattern=r"\S", description="生图提示词，原文发送")],
    output: Annotated[ImageOutput, Depends()],
    image: Annotated[
        list[UploadFile] | None,
        File(max_length=8, description="可选的 1–8 张参考图，同名字段按上传顺序传入"),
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
    return output.generate(prompt=prompt, images=[item.file for item in image or []])
