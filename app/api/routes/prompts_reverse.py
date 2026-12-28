from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.concurrency import run_in_threadpool

from app.api.images import ImageFile, single_image_file
from app.services.prompts_reverse import ReverseMode, ReversePrompts, reverse_prompts
from app.services.sub2api import OptionalReasoningEffort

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
    image: ImageFile,
    model: Annotated[
        str,
        Form(
            pattern=r"\S", description="Sub2API 视觉模型名称", examples=["gpt-6.1-sol"]
        ),
    ],
    mode: Annotated[
        ReverseMode,
        Form(description="standard 标准反推（默认），faithful 定稿还原。均分析一次"),
    ] = "standard",
    reasoning_effort: Annotated[
        OptionalReasoningEffort,
        Form(description="思考程度，可用档位取决于所选模型，留空使用模型默认值"),
    ] = None,
    prompt: Annotated[
        str | None, Form(description="附加画面要求，与反推规则一起使用")
    ] = None,
    system_prompt: Annotated[
        str | None,
        Form(
            description="仅覆盖本次所选模式的规则，留空使用对应默认文件。可传纯文本或包含双语模板的完整规则。"
        ),
    ] = None,
) -> ReversePrompts:
    """标准反推忽略文字和小图，定稿还原保留分区、字标与留白。均返回中英文提示词。"""
    source = await single_image_file(request, image)
    return await run_in_threadpool(
        reverse_prompts,
        image=source,
        mode=mode,
        model=model,
        reasoning_effort=reasoning_effort,
        prompt=prompt,
        system_prompt=system_prompt,
    )
