"""根据单幅参考图、产品资料和策划确定摄影场景。"""

import json
from pathlib import Path
from typing import Annotated, Any, BinaryIO

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.config import settings
from app.services import sub2api

RULES_PATH = Path(__file__).resolve().parents[2] / "prompt" / "scene_decision.md"

# 输出只交付一套条件，在模型生成和本地校验时都限制用“或”并列备选。
Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^或]+$")
]


class SceneFields(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Environment(SceneFields):
    location: Text | None = Field(description="一个明确的拍摄地点")
    time: Text | None = Field(description="拍摄时段，无时间属性时为空")
    space: Text | None = Field(description="空间布局及前后距离")
    background: Text | None = Field(description="背景内容及布置")
    props: list[Text] = Field(
        description="本幅必要道具和可见拍摄器材，每项只写一个名词。难以辨认的非必要物件直接省略"
    )


class ColorPalette(SceneFields):
    primary_color: Text | None = Field(description="画面主色")
    secondary_colors: list[Text] = Field(description="辅助色")
    accent_color: Text | None = Field(
        description="有助于展示卖点的小面积颜色，无需强调填 null。产品配色须由产品资料或策划明确确认，不能取自参考器材的装饰细节"
    )
    color_temperature: Text | None = Field(description="色温及冷暖倾向")


class Lighting(SceneFields):
    key_light: Text | None = Field(
        description="实际光源名称，附件仅写在括号内，例如“摄影常亮灯（八角柔光箱、双层柔光布）”。无附件只写光源名"
    )
    fill_light: Text | None = Field(description="辅光来源及作用，无辅光时为空")
    direction: Text | None = Field(description="光源位置和照射方向")
    coverage: Text | None = Field(description="照射范围和可观察的受光效果")


class AmbientLight(SceneFields):
    brightness: Text | None = Field(
        description="仅说明环境光来源及强弱，不重复主光设置"
    )
    background_brightness: Text | None = Field(description="背景受光及相对主体的明暗")
    spatial_depth: Text | None = Field(description="前景、中景、背景的空间层次")


class Composition(SceneFields):
    subject_position: Text | None = Field(description="主体位置及相对关系")
    shot_type: Text | None = Field(
        description="本幅景别与取景范围，有单幅图框时严格按其宽高确定画幅方向"
    )
    depth_of_field: Text | None = Field(description="景深及虚化程度")
    camera_position: Text | None = Field(description="拍摄本幅照片的机位与观察角度")
    focus: Text | None = Field(description="具体对焦位置")
    product_position: Text | None = Field(
        description="产品位置、朝向及实际安装状态，保持与主光描述一致，不入镜时为空"
    )


class SceneDecision(SceneFields):
    environment: Environment
    color_palette: ColorPalette
    lighting: Lighting
    ambient_light: AmbientLight
    composition: Composition
    visual_style: Text | None = Field(description="画面风格、视觉调性与材质质感")


def _load_rules() -> str:
    try:
        rules = RULES_PATH.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        rules = ""
    if not rules:
        raise HTTPException(
            503,
            detail={
                "code": "PROMPT_NOT_CONFIGURED",
                "message": "场景分析规则缺失或不可用",
            },
        )
    return rules


def decide_scene(
    *,
    image: BinaryIO,
    product_info: dict[str, Any],
    planning: dict[str, Any],
    prompt: str | None = None,
) -> SceneDecision:
    """整份保留产品资料和策划的原有结构，反推原文与系统规则分开传递。"""
    materials = {
        "product_info": product_info,
        "planning": planning,
        "prompt": prompt if prompt and prompt.strip() else None,
    }
    try:
        text = json.dumps(materials, ensure_ascii=False, allow_nan=False)
    except ValueError:
        raise HTTPException(422, detail="产品信息和策划须为有效的 JSON 对象") from None

    reference = sub2api.image_input(image)
    return sub2api.request_structured(
        instructions=_load_rules(),
        model=settings.SUB2API_ANALYSIS_MODEL,
        content=[{"type": "input_text", "text": text}, reference],
        output_type=SceneDecision,
    )
