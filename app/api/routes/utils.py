from fastapi import APIRouter

router = APIRouter(prefix="/utils", tags=["utils"])


@router.get("/health-check/", summary="检查服务状态")
async def health_check() -> bool:
    return True
