"""组合人像精修的默认提示词与本次补充要求。"""

from pathlib import Path

from fastapi import HTTPException

RULES_PATH = (
    Path(__file__).resolve().parents[2] / "prompt" / "images_portrait_retouch.md"
)


def portrait_retouch_prompt(prompt: str | None = None) -> str:
    try:
        rules = RULES_PATH.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        rules = ""
    if not rules:
        raise HTTPException(
            503,
            detail={
                "code": "PROMPT_NOT_CONFIGURED",
                "message": "默认人像精修提示词缺失或不可用",
            },
        )

    extra = (prompt or "").strip()
    if not extra:
        return rules
    return f"{rules}\n\n补充要求（在遵循以上精修规则的前提下执行）：\n{extra}"
