"""单幅场景分析接口。"""

from contextlib import AsyncExitStack
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, Json, ValidationError
from starlette.datastructures import FormData
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.images import ImageFile, single_image_file
from app.services.scene_decision import SceneDecision, decide_scene

router = APIRouter(tags=["prompts"])

# 表单通过文本传入原始资料，内部字段沿用各自项目的结构。
JsonObject = Json[Annotated[dict[str, Any], Field(min_length=1)]]


class SceneForm(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    image: ImageFile = Field(json_schema_extra={"format": "binary"})
    product_info: JsonObject = Field(
        description="产品分析资料，填写完整的 JSON 对象文本"
    )
    prompt: str | None = Field(
        default=None, description="本幅参考图的反推原文，可省略或留空"
    )
    planning: JsonObject = Field(description="人工策划，填写原始 JSON 对象文本")


def _form_error(message: str, *path: str) -> RequestValidationError:
    return RequestValidationError(
        [{"type": "value_error", "loc": ("body", *path), "msg": message}]
    )


def _parse_form(form: FormData) -> SceneForm:
    # 单值映射会覆盖同名项，先检查文本字段。图片数量由共用上传校验检查。
    for name in form:
        if name != "image" and len(form.getlist(name)) != 1:
            raise _form_error("表单字段不能重复", name)
    try:
        return SceneForm.model_validate(dict(form))
    except ValidationError as exc:
        errors = exc.errors(
            include_input=False, include_context=False, include_url=False
        )
        for error in errors:
            error["loc"] = ("body", *error["loc"])
        raise RequestValidationError(errors) from None


@router.post(
    "/scene_decision",
    summary="单幅场景分析与决策",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {"schema": SceneForm.model_json_schema()}
            },
        }
    },
    responses={
        413: {"description": "参考图为空或超过 15 MB"},
        415: {"description": "请求须使用 multipart/form-data"},
        422: {"description": "表单字段、JSON 资料、图片数量或内容无效"},
        502: {"description": "模型调用失败或场景分析结果无效"},
        503: {"description": "场景分析规则或模型配置不可用，或上游服务繁忙、额度受限"},
    },
)
async def scene_decision(request: Request) -> SceneDecision:
    """上传一张场景参考图，将 product_info 和 planning 分别作为 JSON 文本提交。

    prompt 可直接使用本幅反推结果中的 prompt_zh。返回场景环境、色彩搭配、
    光源关系、环境亮度、构图关系和画面风格，不触发其他处理。
    """
    media_type = (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if media_type != "multipart/form-data":
        raise HTTPException(
            415, detail="请使用 multipart/form-data 提交场景参考图和资料"
        )

    async with AsyncExitStack() as stack:
        try:
            form = await stack.enter_async_context(
                request.form(max_files=2, max_fields=4)
            )
        except (StarletteHTTPException, ValueError, LookupError):
            raise _form_error("表单格式或字段数量无效") from None

        fields = _parse_form(form)
        source = await single_image_file(request, fields.image)
        return await run_in_threadpool(
            decide_scene,
            image=source,
            product_info=fields.product_info,
            prompt=fields.prompt,
            planning=fields.planning,
        )
