from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.services.prompts_reverse import ReversePrompts, reverse_prompts
from app.services.sub2api import MAX_IMAGE_BYTES

router = APIRouter(tags=["prompts"])


@router.post(
    "/prompts_reverse",
    summary="从参考图反推中英文绘图提示词",
    responses={
        413: {"description": "图片为空或超过 15 MB"},
        422: {"description": "参数、图片数量或图片内容无效"},
        502: {"description": "模型调用失败或双语结果无效"},
        503: {"description": "反推规则或模型配置不可用，或上游服务繁忙"},
    },
)
async def prompts_reverse(
    request: Request,
    image: Annotated[
        UploadFile, File(description="一张 PNG、JPEG 或 WebP 参考图，最大 15 MB")
    ],
    model: Annotated[
        str,
        Form(
            pattern=r"\S", description="Sub2API 视觉模型名称", examples=["gpt-6.1-sol"]
        ),
    ],
    prompt: Annotated[
        str | None, Form(description="附加画面要求，留空时按默认规则反推")
    ] = None,
) -> ReversePrompts:
    """提取电商摄影画面，剔除原图中的文字和图形标注，返回中文和 Midjourney 英文提示词。"""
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
    return await run_in_threadpool(
        reverse_prompts, image=image.file, model=model, prompt=prompt
    )
