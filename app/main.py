"""FastAPI 入口：路由注册 + CORS + 建表。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routers import products, orders, agent, stats

# 启动即建表（起步用 SQLite 零运维；上线改 MySQL 只改连接串）
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="猪肉摊智能经营系统",
    description="顾客消息 → AI 解析订单 → 摊主看板备货 → 数据反哺经营",
    version="0.1.0",
)

# PWA / H5 跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 上线后收紧为具体域名
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (products.router, orders.router, agent.router, stats.router):
    app.include_router(router)


@app.get("/health", tags=["系统"])
def health():
    """健康检查：部署后验证服务活着。"""
    return {"status": "ok"}
