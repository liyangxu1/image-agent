"""根据默认公式或本次改写指令生成中文生图提示词。"""

from collections.abc import Sequence
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.services import sub2api

RULES_PATH = (
    Path(__file__).resolve().parents[2] / "prompt" / "prompts_formula_rewrite.md"
)


class RewrittenPrompt(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    prompt: str = Field(
        pattern=r"[\u4e00-\u9fff]",
        description="改写后可直接用于生图的中文提示词，只包含最终正文。",
    )


def _default_formula() -> str:
    try:
        rules = RULES_PATH.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        rules = ""
    if not rules:
        raise HTTPException(
            503,
            detail={
                "code": "PROMPT_NOT_CONFIGURED",
                "message": "默认改写公式缺失或不可用",
            },
        )
    return rules


def rewrite_formula(
    *,
    original_prompt: str,
    rewrite_prompt: str | None = None,
    model: str | None = None,
    reasoning_effort: sub2api.ReasoningEffort | None = None,
    images: Sequence[BinaryIO] = (),
) -> RewrittenPrompt:
    instructions = (rewrite_prompt or "").strip() or _default_formula()
    selected_model = (model or "").strip() or settings.SUB2API_ANALYSIS_MODEL
    content = [{"type": "input_text", "text": original_prompt}]
    content.extend(sub2api.image_input(image) for image in images)
    return sub2api.request_structured(
        instructions=instructions,
        model=selected_model,
        content=content,
        reasoning_effort=reasoning_effort,
        output_type=RewrittenPrompt,
    )
