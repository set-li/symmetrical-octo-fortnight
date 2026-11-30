"""订单接口：CRUD + 状态机 + 顾客归一。摊主端看板的数据源。"""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Customer, Order, OrderItem, Product
from app.schemas import OrderCreate, OrderOut, OrderStatusUpdate

router = APIRouter(prefix="/orders", tags=["订单"])

# 状态机：待备货 → 已备好 → 已完成/已取消（不允许跳跃或回退）
ALLOWED_TRANSITIONS = {
    "pending": {"prepared", "cancelled"},
    "prepared": {"done", "cancelled"},
    "done": set(),
    "cancelled": set(),
}


def _order_to_out(order: Order) -> OrderOut:
    """ORM → 响应 dto，带上顾客信息（摊主端要看到是谁订的）。"""
    return OrderOut(
        id=order.id,
        status=order.status,
        need_confirm=order.need_confirm,
        wechat_id=order.customer.wechat_id,
        nickname=order.customer.nickname,
        raw_message=order.raw_message,
        pickup_date=order.pickup_date,
        note=order.note,
        created_at=order.created_at,
        items=[
            {
                "id": i.id,
                "product_id": i.product_id,
                "product_name": i.product_name,
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "note": i.note,
            }
            for i in order.items
        ],
    )


@router.get("/", response_model=list[OrderOut], summary="订单列表（摊主看板）")
def list_orders(
    status: str | None = Query(None, description="按状态筛选：pending/prepared/done/cancelled"),
    pickup_date: str | None = Query(None, description="按取货日期筛选，如 2026-12-01"),
    db: Session = Depends(get_db),
):
    """今日/明日订单列表。默认按创建时间倒序，待备货的排前面。"""
    stmt = select(Order).options(joinedload(Order.customer), joinedload(Order.items))
    if status:
        if status not in ALLOWED_TRANSITIONS:
            raise HTTPException(status_code=400, detail=f"非法状态：{status}")
        stmt = stmt.where(Order.status == status)
    if pickup_date:
        stmt = stmt.where(Order.pickup_date == pickup_date)
    stmt = stmt.order_by(Order.created_at.desc())
    return [_order_to_out(o) for o in db.scalars(stmt).unique()]


@router.get("/{order_id}", response_model=OrderOut, summary="订单详情")
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.customer), joinedload(Order.items))
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=404, detail=f"订单 {order_id} 不存在")
    return _order_to_out(order)


@router.post("/", response_model=OrderOut, status_code=201, summary="新建订单")
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    """建单：顾客按微信号归一（不存在则自动创建），明细按品名匹配 SKU 并锁定单价快照。"""
    # 1. 顾客归一：同一微信号复用，不重复建
    customer = db.scalar(select(Customer).where(Customer.wechat_id == payload.wechat_id))
    if not customer:
        customer = Customer(wechat_id=payload.wechat_id, nickname=payload.nickname)
        db.add(customer)
        db.flush()  # 拿到 customer.id
    elif payload.nickname and customer.nickname != payload.nickname:
        customer.nickname = payload.nickname  # 顾客改昵称则更新

    # 2. 建订单
    order = Order(
        customer_id=customer.id,
        status="pending",
        raw_message=payload.raw_message,
        pickup_date=payload.pickup_date,
        note=payload.note,
        need_confirm=payload.need_confirm,
    )
    db.add(order)
    db.flush()  # 拿到 order.id

    # 3. 明细：品名匹配当日 SKU，价格取当前值做快照
    for item in payload.items:
        product = db.scalar(select(Product).where(Product.name == item.product_name))
        order.items.append(
            OrderItem(
                order_id=order.id,
                product_id=product.id if product else None,  # 不匹配留空，不硬猜
                product_name=item.product_name,  # 冗余存原名
                quantity=item.quantity,
                unit_price=item.unit_price if item.unit_price > 0 else (product.price if product else 0.0),
                note=item.note,
            )
        )

    db.commit()
    db.refresh(order)
    # 重新加载关系供响应序列化
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.customer), joinedload(Order.items))
        .where(Order.id == order.id)
    )
    return _order_to_out(order)


@router.patch("/{order_id}/status", response_model=OrderOut, summary="改状态（状态机校验）")
def update_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
):
    """一键标记"已备好"等。非法跳转（如 done→pending）返回 409。"""
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"订单 {order_id} 不存在")

    current = order.status
    target = payload.status
    if target not in ALLOWED_TRANSITIONS[current]:
        allowed = ", ".join(sorted(ALLOWED_TRANSITIONS[current])) or "无（终态）"
        raise HTTPException(
            status_code=409,
            detail=f"非法状态跳转：{current} → {target}。{current} 只能转到：{allowed}",
        )

    order.status = target
    db.commit()
    db.refresh(order)
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.customer), joinedload(Order.items))
        .where(Order.id == order.id)
    )
    return _order_to_out(order)


@router.delete("/{order_id}", status_code=204, summary="删除订单")
def delete_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"订单 {order_id} 不存在")
    db.delete(order)  # cascade 自动删明细
    db.commit()
    return Response(status_code=204)
