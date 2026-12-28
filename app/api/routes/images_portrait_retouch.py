from typing import Annotated, BinaryIO

from fastapi import APIRouter, Depends, Form
from fastapi.responses import FileResponse

from app.api.images import IMAGE_RESPONSES, ImageOutput, single_image_file
from app.services.images_portrait_retouch import portrait_retouch_prompt

router = APIRouter(tags=["images"])


@router.post(
    "/images_portrait_retouch",
    summary="人像精修",
    response_class=FileResponse,
    responses={
        **IMAGE_RESPONSES,
        422: {"description": "请上传一张有效的人像照片，并检查生图参数"},
        503: {"description": "精修提示词或生图配置不可用，或服务繁忙、额度受限"},
    },
)
def images_portrait_retouch(
    image: Annotated[BinaryIO, Depends(single_image_file)],
    output: Annotated[ImageOutput, Depends()],
    prompt: Annotated[
        str | None,
        Form(description="补充精修要求，省略或留空时仅使用默认正向和负面提示词"),
    ] = None,
) -> FileResponse:
    """上传一张人像照片，按默认规则精修，返回一张图片。

    补充要求不会替换默认规则。模型由服务端配置，与生图接口共用。
    省略 size 时按原图比例计算尺寸。
    """
    return output.generate(prompt=portrait_retouch_prompt(prompt), images=[image])
