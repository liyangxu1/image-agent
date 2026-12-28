"""按标准反推或定稿还原规则从一张参考图提取中英文提示词。"""

import re
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from typing import BinaryIO, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services import sub2api

RULES_PATH = Path(__file__).resolve().parents[2] / "prompt" / "prompts_reverse.md"
FAITHFUL_RULES_PATH = RULES_PATH.with_name("prompts_reverse_faithful.md")
ReverseMode = Literal["standard", "faithful"]
SEPARATORS = " \r\t\n，。,.；;"


class ReversePrompts(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    prompt_zh: str = Field(min_length=1, description="中文提示词")
    prompt_en: str = Field(min_length=1, description="Midjourney 英文提示词")


def _load_rules(
    system_prompt: str | None = None, mode: ReverseMode = "standard"
) -> tuple[str, ReversePrompts | None]:
    # 自定义规则仅用于当前请求，纯文本直接使用模型双语正文。
    override = (system_prompt or "").strip()
    try:
        path = FAITHFUL_RULES_PATH if mode == "faithful" else RULES_PATH
        rules = override or path.read_text(encoding="utf-8").strip()
        if not rules:
            raise ValueError("缺少反推规则")
        instructions, marker, block = rules.rpartition("```json")
        # 定稿还原保留原有字标，默认直接使用双语正文。
        if not marker and (override or mode == "faithful"):
            return rules, None
        if not marker or not instructions.strip() or not block.endswith("```"):
            raise ValueError("缺少反推规则或文末 JSON 模板")
        templates = ReversePrompts.model_validate_json(block.removesuffix("```"))
        for template in (templates.prompt_zh, templates.prompt_en):
            start, end = template.split("{content}")
            if not start.strip(SEPARATORS) or not end.strip(SEPARATORS):
                raise ValueError("模板必须包含固定开头和禁令")
    except (OSError, ValueError):
        if override:
            raise HTTPException(
                422,
                detail={
                    "code": "INVALID_PROMPT_TEMPLATE",
                    "message": "请保留文末双语 JSON 模板，每种语言各含一个 {content} 占位符，或改用纯文本规则",
                },
            ) from None
        raise HTTPException(
            503,
            detail={
                "code": "PROMPT_NOT_CONFIGURED",
                "message": "反推规则文件或双语模板不可用",
            },
        ) from None
    return rules, templates


def _assemble(text: str, template: str | None, language_pattern: str) -> str:
    # 模型若回显完整模板，先去掉重复的开头和禁令，再用固定模板组装。
    start, end = template.split("{content}") if template else ("", "")
    for fragment in (start, end):
        if fragment:
            text = re.sub(
                re.escape(fragment.strip(SEPARATORS)), "", text, flags=re.IGNORECASE
            )
    body = text.strip(SEPARATORS) if template else text.strip()
    if "{content}" in body or not re.search(language_pattern, body):
        raise HTTPException(
            502,
            detail={
                "code": "MODEL_OUTPUT_INVALID",
                "message": "模型未返回有效的双语正文",
            },
        )
    return f"{start}{body}{end}"


def reverse_prompts(
    *,
    image: BinaryIO,
    model: str,
    prompt: str | None = None,
    system_prompt: str | None = None,
    reasoning_effort: sub2api.ReasoningEffort | None = None,
    mode: ReverseMode = "standard",
) -> ReversePrompts:
    rules, templates = _load_rules(system_prompt, mode)

    # 每次上传使用独立临时文件，不使用客户端文件名，成功或失败后都清理。
    with TemporaryDirectory(prefix="image-agent-reverse-") as directory:
        path = Path(directory) / "reference"
        with path.open("wb") as target:
            copyfileobj(image, target)
        result = sub2api.analyze_image(
            image=path,
            model=model,
            prompt=rules,
            extra_prompt=prompt,
            include_dimensions=mode == "faithful",
            reasoning_effort=reasoning_effort,
            output_type=ReversePrompts,
        )
    return ReversePrompts(
        prompt_zh=_assemble(
            result.prompt_zh,
            templates.prompt_zh if templates else None,
            r"[\u4e00-\u9fff]",
        ),
        prompt_en=_assemble(
            result.prompt_en, templates.prompt_en if templates else None, r"[A-Za-z]"
        ),
    )
