"""经营看板接口：近 7 日 SKU 销量 / 营业额 / 复购率。D10~12 补齐。"""
from fastapi import APIRouter

router = APIRouter(prefix="/stats", tags=["看板"])


@router.get("/overview")
def overview():
    return {"note": "D10~12 实现", "metrics": ["sku销量", "营业额", "复购率"]}
