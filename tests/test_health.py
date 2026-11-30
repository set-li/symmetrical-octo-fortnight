"""冒烟测试：验证服务能起来。Agent 解析准确率测试集（30 条真实消息）在 D5 补充。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
