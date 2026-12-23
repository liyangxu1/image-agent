from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from app.api import debug
from app.api.main import api_router
from app.core.config import settings

# 允许本机和私有 IPv4 地址上的网页跨端口调用接口，来源须完整匹配。
LAN_ORIGIN = (
    r"https?://(?:localhost|127\.0\.0\.1|\[::1\]|"
    r"(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168)"
    r"(?:\.\d{1,3}){2})(?::\d{1,5})?"
)


def custom_generate_unique_id(route: APIRoute) -> str:
    if route.tags:
        return f"{route.tags[0]}-{route.name}"
    return route.name


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=LAN_ORIGIN,
    allow_methods=["GET", "HEAD", "POST"],
    allow_headers=["*"],
    allow_private_network=True,
    expose_headers=["Content-Disposition"],
)


@app.get("/", include_in_schema=False)
async def home() -> RedirectResponse:
    return RedirectResponse("/debug")


app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(debug.router)
app.mount("/debug/assets", StaticFiles(directory=debug.WEB_DIR), name="debug-assets")
