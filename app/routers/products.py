"""商品接口：完整 CRUD + 高频改价。肉价每天变，改价是一等公民。"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.schemas import ProductCreate, ProductOut

router = APIRouter(prefix="/products", tags=["商品"])


def _get_product_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail=f"商品 {product_id} 不存在")
    return product


@router.get("/", response_model=list[ProductOut], summary="商品列表")
def list_products(
    only_active: bool = Query(True, description="只显示在售商品（Agent Prompt 只注入在售 SKU）"),
    db: Session = Depends(get_db),
):
    stmt = select(Product)
    if only_active:
        stmt = stmt.where(Product.is_active.is_(True))
    stmt = stmt.order_by(Product.id)
    return list(db.scalars(stmt))


@router.get("/{product_id}", response_model=ProductOut, summary="商品详情")
def get_product(product_id: int, db: Session = Depends(get_db)):
    return _get_product_or_404(db, product_id)


@router.post("/", response_model=ProductOut, status_code=201, summary="新建商品")
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    # 品名唯一，避免 Agent Prompt 里出现同名 SKU
    exists = db.scalar(select(Product).where(Product.name == payload.name))
    if exists:
        raise HTTPException(status_code=409, detail=f"商品 '{payload.name}' 已存在")
    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.patch("/{product_id}", response_model=ProductOut, summary="更新商品信息")
def update_product(product_id: int, payload: ProductCreate, db: Session = Depends(get_db)):
    product = _get_product_or_404(db, product_id)
    data = payload.model_dump()
    # 改名时校验唯一性
    dup = db.scalar(select(Product).where(Product.name == data["name"], Product.id != product_id))
    if dup:
        raise HTTPException(status_code=409, detail=f"商品 '{data['name']}' 已存在")
    for key, value in data.items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


@router.patch("/{product_id}/price", response_model=ProductOut, summary="高频改价（肉价每天变）")
def update_price(
    product_id: int,
    price: float = Query(..., ge=0, description="新价格（元/斤）"),
    db: Session = Depends(get_db),
):
    """只改价格一个字段，摊主每天开盘改价用。"""
    product = _get_product_or_404(db, product_id)
    product.price = price
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}", status_code=204, summary="删除商品")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = _get_product_or_404(db, product_id)
    db.delete(product)
    db.commit()
    return None
