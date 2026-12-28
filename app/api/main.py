from fastapi import APIRouter

from app.api.routes import (
    images_generate,
    images_portrait_retouch,
    prompts_formula_rewrite,
    prompts_reverse,
    scene_decision,
    utils,
)

api_router = APIRouter()
api_router.include_router(images_generate.router)
api_router.include_router(images_portrait_retouch.router)
api_router.include_router(prompts_formula_rewrite.router)
api_router.include_router(prompts_reverse.router)
api_router.include_router(scene_decision.router)
api_router.include_router(utils.router)
