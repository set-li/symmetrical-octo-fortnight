"""看板接口测试：真实数据库聚合，验证指标口径。"""
import pytest

from app.database import SessionLocal, Base, engine
from app.models import Customer, Order, OrderItem, Product
from app.routers.stats import overview


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    yield db
    db.close()


def test_overview_empty_db(db_session):
    """空库也能返回结构完整的看板，不报错。"""
    db = db_session
    # 清理可能存在的测试数据
    db.query(OrderItem).delete()
    db.query(Order).delete()
    db.commit()

    r = overview(db)
    assert "today" in r and "daily" in r and "top_skus" in r
    assert r["today"]["orders"] == 0
    assert len(r["daily"]) == 7
    assert r["repeat_rate"] == 0


def test_overview_aggregates_orders(db_session):
    """建两单：一笔待备货、一笔取消，验证金额口径与取消单不计营业额。"""
    db = db_session
    db.query(OrderItem).delete()
    db.query(Order).delete()
    db.query(Customer).delete()
    db.commit()

    customer = Customer(wechat_id="stats_test_user", nickname="测试")
    db.add(customer)
    db.flush()
    p = db.query(Product).first()
    price = p.price if p else 30.0

    active = Order(customer_id=customer.id, status="pending", raw_message="两斤排骨")
    active.items.append(OrderItem(product_name="排骨", quantity=2.0, unit_price=price))
    cancelled = Order(customer_id=customer.id, status="cancelled", raw_message="一斤五花肉")
    cancelled.items.append(OrderItem(product_name="五花肉", quantity=1.0, unit_price=25.0))
    db.add_all([active, cancelled])
    db.commit()

    r = overview(db)
    assert r["today"]["orders"] == 2
    assert r["today"]["pending"] == 1
    # 取消单不计金额：今日营业额 = 2 × price
    assert r["today"]["revenue"] == round(2 * price, 2)
    names = [s["name"] for s in r["top_skus"]]
    assert "排骨" in names and "五花肉" in names

    # 清理本次数据
    db.query(OrderItem).delete()
    db.query(Order).delete()
    db.query(Customer).filter_by(wechat_id="stats_test_user").delete()
    db.commit()
