from fastapi import APIRouter

from app.api.routes import images_generate, prompts_reverse, utils

api_router = APIRouter()
api_router.include_router(images_generate.router)
api_router.include_router(prompts_reverse.router)
api_router.include_router(utils.router)
