"""商品/订单接口集成测试：用内存 SQLite，不碰真实数据库。"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

# 内存数据库，整个测试会话共用一份
engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_tables():
    """每个测试前清空表，保证用例互不干扰。"""
    for table in reversed(Base.metadata.sorted_tables):
        with engine.begin() as conn:
            conn.execute(table.delete())
    yield


# ---------- 商品 ----------
def test_product_crud_and_price():
    # 新建
    r = client.post("/products/", json={"name": "排骨", "price": 32.0, "unit": "斤"})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert r.json()["price"] == 32.0

    # 重名冲突
    r2 = client.post("/products/", json={"name": "排骨", "price": 30.0})
    assert r2.status_code == 409

    # 高频改价
    r3 = client.patch(f"/products/{pid}/price?price=35.5")
    assert r3.status_code == 200
    assert r3.json()["price"] == 35.5

    # 下架后默认列表看不到
    client.patch(f"/products/{pid}", json={"name": "排骨", "price": 35.5, "is_active": False})
    assert all(p["id"] != pid for p in client.get("/products/").json())
    assert any(p["id"] == pid for p in client.get("/products/?only_active=false").json())

    # 删除
    assert client.delete(f"/products/{pid}").status_code == 204
    assert client.get(f"/products/{pid}").status_code == 404


# ---------- 订单 ----------
def _create_order(**overrides):
    payload = {
        "wechat_id": "wx_001",
        "nickname": "张三",
        "raw_message": "明天两斤排骨剁小块",
        "pickup_date": "2026-12-01",
        "items": [{"product_name": "排骨", "quantity": 2.0}],
    }
    payload.update(overrides)
    return client.post("/orders/", json=payload)


def test_order_create_and_customer_normalization():
    # 先建一个商品做价格快照
    client.post("/products/", json={"name": "排骨", "price": 32.0})

    r = _create_order()
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "pending"
    assert data["nickname"] == "张三"
    assert data["items"][0]["unit_price"] == 32.0  # 价格快照
    assert data["items"][0]["product_id"] is not None  # 匹配到 SKU

    # 同一微信号再下单 → 顾客复用，昵称更新
    r2 = _create_order(nickname="张三丰", items=[{"product_name": "五花肉", "quantity": 1.0}])
    assert r2.status_code == 201
    assert r2.json()["nickname"] == "张三丰"
    # 未匹配 SKU 的品名：product_id 留空，不硬猜
    assert r2.json()["items"][0]["product_id"] is None


def test_order_state_machine():
    client.post("/products/", json={"name": "排骨", "price": 32.0})
    oid = _create_order().json()["id"]

    # pending → prepared 合法
    r = client.patch(f"/orders/{oid}/status", json={"status": "prepared"})
    assert r.status_code == 200
    assert r.json()["status"] == "prepared"

    # prepared → done 合法
    assert client.patch(f"/orders/{oid}/status", json={"status": "done"}).status_code == 200

    # done → pending 非法（终态不可回退）
    r3 = client.patch(f"/orders/{oid}/status", json={"status": "pending"})
    assert r3.status_code == 409
    assert "非法状态跳转" in r3.json()["detail"]


def test_order_filter_and_need_confirm():
    client.post("/products/", json={"name": "排骨", "price": 32.0})
    _create_order(pickup_date="2026-12-01")
    _create_order(wechat_id="wx_002", pickup_date="2026-12-02", need_confirm=True)

    assert len(client.get("/orders/?pickup_date=2026-12-01").json()) == 1
    assert len(client.get("/orders/?status=pending").json()) == 2
    assert any(o["need_confirm"] for o in client.get("/orders/").json())


def test_order_requires_at_least_one_item():
    r = client.post("/orders/", json={"wechat_id": "wx_003", "items": []})
    assert r.status_code == 422  # Pydantic min_length 校验
