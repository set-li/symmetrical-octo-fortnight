"""FastAPI 入口：路由注册 + CORS + 建表 + 静态 H5 托管。"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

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


# ---------- 静态 H5 / PWA ----------
WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    """Service Worker 必须在根路径才能控制整个站点。"""
    return FileResponse(
        WEB_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


@app.get("/", include_in_schema=False)
def index():
    """根路径 = 摊主端看板。"""
    return FileResponse(WEB_DIR / "index.html")


# 挂载 /web/* 静态资源（放在 API 路由之后，不抢接口）
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")
