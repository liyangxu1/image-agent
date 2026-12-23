from contextlib import AsyncExitStack

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.prompts_formula_rewrite import RewrittenPrompt, rewrite_formula
from app.services.sub2api import OptionalReasoningEffort

router = APIRouter(tags=["prompts"])


class RewriteFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_prompt: str = Field(
        pattern=r"\S", description="待改写的原始提示词，可说明各张参考图的用途"
    )
    rewrite_prompt: str | None = Field(
        default=None, description="本次改写指令，填写时替代默认公式，留空使用默认公式"
    )
    model: str | None = Field(
        default=None, description="模型名称，留空使用服务端配置的 Sub2API 分析模型"
    )
    reasoning_effort: OptionalReasoningEffort = Field(
        default=None, description="思考程度，可用档位取决于所选模型，留空使用模型默认值"
    )


class RewriteForm(RewriteFields):
    image: list[UploadFile] = Field(
        default_factory=list,
        max_length=8,
        description="0–8 张单帧 PNG、JPEG 或 WebP 参考图，每张最大 15 MB，按上传顺序使用",
        json_schema_extra={"items": {"type": "string", "format": "binary"}},
    )


@router.post(
    "/prompts_formula_rewrite",
    summary="提示词公式改写",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {"schema": RewriteForm.model_json_schema()},
                "application/json": {"schema": RewriteFields.model_json_schema()},
                "application/x-www-form-urlencoded": {
                    "schema": RewriteFields.model_json_schema()
                },
            },
        }
    },
    responses={
        413: {"description": "单张参考图为空或超过 15 MB"},
        415: {"description": "请求须使用 JSON 或表单"},
        422: {"description": "原始提示词、参数、参考图数量或内容无效"},
        502: {"description": "模型调用失败或改写结果无效"},
        503: {"description": "默认公式或模型配置不可用，或上游服务繁忙"},
    },
)
async def prompts_formula_rewrite(request: Request) -> RewrittenPrompt:
    """按主体、动作、场景、构图、风格和约束改写中文生图提示词。

    纯文字可用 JSON 或表单。带图时使用 multipart/form-data，多张图重复提交 image 字段。
    """
    media_type = (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    # 保持上传文件可读，模型调用结束或出错后统一关闭。
    async with AsyncExitStack() as stack:
        try:
            if media_type == "application/json":
                fields = RewriteFields.model_validate_json(await request.body())
                images = []
            elif media_type in {
                "multipart/form-data",
                "application/x-www-form-urlencoded",
            }:
                form = await stack.enter_async_context(request.form())
                files = [item for item in form.getlist("image") if item != ""]
                fields = RewriteForm.model_validate({**form, "image": files})
                images = [item.file for item in fields.image]
            else:
                raise HTTPException(
                    415, detail="请使用 JSON 或表单提交，带图时使用 multipart/form-data"
                )
        except ValidationError as exc:
            errors = exc.errors(
                include_input=False, include_context=False, include_url=False
            )
            for error in errors:
                error["loc"] = ("body", *error["loc"])
            raise RequestValidationError(errors) from None

        return await run_in_threadpool(
            rewrite_formula,
            original_prompt=fields.original_prompt,
            rewrite_prompt=fields.rewrite_prompt,
            model=fields.model,
            reasoning_effort=fields.reasoning_effort,
            images=images,
        )
