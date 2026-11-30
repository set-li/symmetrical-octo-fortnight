"""商品接口：CRUD + 高频改价。业务逻辑留到 D2 补齐。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(prefix="/products", tags=["商品"])


@router.get("/")
def list_products(db: Session = Depends(get_db)):
    """商品列表（含在售 SKU，供 Agent Prompt 注入）。"""
    return {"items": [], "note": "D2 实现"}


@router.post("/")
def create_product(db: Session = Depends(get_db)):
    return {"note": "D2 实现"}


@router.patch("/{product_id}/price")
def update_price(product_id: int, db: Session = Depends(get_db)):
    """高频改价：肉价每天变。"""
    return {"note": "D2 实现"}
