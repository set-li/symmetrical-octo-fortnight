"""ORM 模型：商品 / 顾客 / 订单 / 订单明细 / 知识库。"""
from datetime import datetime

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Product(Base):
    """商品（肉品 SKU）。肉价每天变，price 字段可高频改。"""
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, index=True)  # 如"排骨""五花肉"
    price: Mapped[float] = mapped_column(Float, default=0.0)  # 元/斤
    unit: Mapped[str] = mapped_column(String(10), default="斤")
    stock_note: Mapped[str | None] = mapped_column(String(200), nullable=True)  # 备货备注
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # 下架商品不进 Prompt
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Customer(Base):
    """顾客：微信号做唯一标识。"""
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    wechat_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    nickname: Mapped[str | None] = mapped_column(String(50), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Order(Base):
    """订单。状态机：pending(待备货) → prepared(已备好) → done(已完成) / cancelled(已取消)。"""
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    raw_message: Mapped[str | None] = mapped_column(Text, nullable=True)  # 顾客原始消息
    need_confirm: Mapped[bool] = mapped_column(Boolean, default=False)  # 低置信度转人工
    pickup_date: Mapped[str | None] = mapped_column(String(20), nullable=True)  # 取货日期
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)

    customer: Mapped["Customer"] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    """订单明细：一个 SKU 一行。"""
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    product_name: Mapped[str] = mapped_column(String(50))  # 冗余存名字，防商品改名
    quantity: Mapped[float] = mapped_column(Float, default=0.0)  # 斤数
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)  # 下单时价格快照
    note: Mapped[str | None] = mapped_column(String(100), nullable=True)  # 如"剁小块"

    order: Mapped["Order"] = relationship(back_populates="items")


class KnowledgeChunk(Base):
    """RAG 知识库：选肉技巧 / 做法 / 价格规则 / 取货规则。"""
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question: Mapped[str] = mapped_column(Text)  # 标准问法
    answer: Mapped[str] = mapped_column(Text)  # 标准答案
    tags: Mapped[str | None] = mapped_column(String(200), nullable=True)  # 逗号分隔关键词
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
