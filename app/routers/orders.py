"""订单接口：CRUD + 状态机。业务逻辑留到 D3~4 补齐。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(prefix="/orders", tags=["订单"])

# 状态机：pending(待备货) → prepared(已备好) → done(已完成) / cancelled(已取消)
ALLOWED_TRANSITIONS = {
    "pending": {"prepared", "cancelled"},
    "prepared": {"done", "cancelled"},
    "done": set(),
    "cancelled": set(),
}


@router.get("/")
def list_orders(db: Session = Depends(get_db)):
    """今日/明日订单列表，摊主端看板用。"""
    return {"items": [], "note": "D3~4 实现"}


@router.post("/")
def create_order(db: Session = Depends(get_db)):
    return {"note": "D3~4 实现"}


@router.patch("/{order_id}/status")
def update_status(order_id: int, db: Session = Depends(get_db)):
    """一键标记"已备好"，状态机校验。"""
    return {"note": "D3~4 实现"}
