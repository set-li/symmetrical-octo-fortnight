"""经营看板接口：今日概览 / 近 7 日趋势 / SKU 销量排行 / 复购率。

摊主端 H5 的数据源。全部从真实订单表聚合，不造假数据。
"""
from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Order, OrderItem

router = APIRouter(prefix="/stats", tags=["看板"])


def _order_total(order: Order) -> float:
    """订单金额 = 明细数量 × 下单时单价快照（取消单不计）。"""
    if order.status == "cancelled":
        return 0.0
    return sum((i.quantity or 0) * (i.unit_price or 0) for i in order.items)


@router.get("/overview", summary="经营看板总览")
def overview(db: Session = Depends(get_db)):
    """今日核心指标 + 近 7 日趋势 + 热销 SKU。

    前端首屏一次请求拿全，避免多次往返。
    """
    today = date.today()
    week_ago = today - timedelta(days=6)

    orders = list(db.scalars(select(Order)))
    # 按日期分组（订单建在 created_at 上）
    by_day: dict[date, list[Order]] = defaultdict(list)
    for o in orders:
        by_day[o.created_at.date()].append(o)

    today_orders = by_day.get(today, [])
    pending_count = sum(1 for o in orders if o.status == "pending")
    prepared_count = sum(1 for o in orders if o.status == "prepared")
    need_confirm_count = sum(1 for o in orders if o.need_confirm)

    # 客单价：有金额的有效订单
    paid_orders = [o for o in orders if o.status in ("prepared", "done")]
    avg_order = round(sum(_order_total(o) for o in paid_orders) / len(paid_orders), 2) if paid_orders else 0.0

    # 近 7 日趋势（含无单的日期，前端画柱状图）
    daily = []
    for i in range(7):
        day = week_ago + timedelta(days=i)
        day_orders = by_day.get(day, [])
        daily.append({
            "date": day.strftime("%m-%d"),
            "orders": len(day_orders),
            "revenue": round(sum(_order_total(o) for o in day_orders), 2),
        })

    # 热销 SKU（近 7 日，按斤数排序）
    week_orders = [o for d, os in by_day.items() if week_ago <= d <= today for o in os]
    sku_qty: dict[str, float] = defaultdict(float)
    sku_amount: dict[str, float] = defaultdict(float)
    for o in week_orders:
        for i in o.items:
            sku_qty[i.product_name] += i.quantity or 0
            sku_amount[i.product_name] += (i.quantity or 0) * (i.unit_price or 0)
    top_skus = [
        {
            "name": name,
            "quantity": round(qty, 2),
            "amount": round(sku_amount[name], 2),
        }
        for name, qty in sorted(sku_qty.items(), key=lambda kv: -kv[1])[:8]
    ]

    # 复购率：近 7 日下单 ≥2 次的顾客占比
    customer_counts: dict[int, int] = defaultdict(int)
    for o in week_orders:
        customer_counts[o.customer_id] += 1
    repeat_customers = sum(1 for c in customer_counts.values() if c >= 2)
    repeat_rate = round(repeat_customers / len(customer_counts) * 100, 1) if customer_counts else 0.0

    return {
        "today": {
            "orders": len(today_orders),
            "revenue": round(sum(_order_total(o) for o in today_orders), 2),
            "pending": pending_count,
            "prepared": prepared_count,
            "need_confirm": need_confirm_count,
            "avg_order": avg_order,
        },
        "daily": daily,
        "top_skus": top_skus,
        "repeat_rate": repeat_rate,
        "total_orders": len(orders),
        "total_customers": len(customer_counts),
    }
