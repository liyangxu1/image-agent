"""为调试页提供静态界面和可公开的默认参数。"""

from pathlib import Path

from fastapi import APIRouter, Response
from fastapi.responses import FileResponse, JSONResponse

from app.core.config import settings
from app.services import (
    images_portrait_retouch,
    prompts_formula_rewrite,
    prompts_reverse,
    sub2api,
)

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
router = APIRouter(prefix="/debug", include_in_schema=False)


@router.get("")
def debug_page() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@router.get("/models")
def analysis_models(response: Response) -> list[sub2api.AnalysisModel]:
    response.headers["Cache-Control"] = "private, max-age=60"
    return sub2api.list_analysis_models()


def _prompt_text(path: Path) -> str:
    # 单个模板缺失时，仍允许调试其他接口或手动输入规则。
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return ""


@router.get("/config")
def debug_config() -> JSONResponse:
    return JSONResponse(
        {
            "api": settings.API_V1_STR,
            "model": settings.SUB2API_ANALYSIS_MODEL,
            "reverse": _prompt_text(prompts_reverse.RULES_PATH),
            "reverse_faithful": _prompt_text(prompts_reverse.FAITHFUL_RULES_PATH),
            "formula": _prompt_text(prompts_formula_rewrite.RULES_PATH),
            "retouch": _prompt_text(images_portrait_retouch.RULES_PATH),
        },
        headers={"Cache-Control": "no-store"},
    )
