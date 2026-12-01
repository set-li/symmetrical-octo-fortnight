"""初始化数据：商品 SKU + RAG 知识库。运行：python scripts/seed_data.py"""
import sys
from pathlib import Path

# 直接运行脚本时，把项目根目录加入 sys.path，否则找不到 app 包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, Base, engine
from app.models import Product, KnowledgeChunk


SEED_PRODUCTS = [
    {"name": "排骨", "price": 32.0},
    {"name": "五花肉", "price": 26.0},
    {"name": "梅花肉", "price": 30.0},
    {"name": "里脊肉", "price": 28.0},
    {"name": "前腿肉", "price": 22.0},
    {"name": "后腿肉", "price": 21.0},
    {"name": "猪蹄", "price": 25.0},
    {"name": "猪肝", "price": 12.0},
    {"name": "肉馅", "price": 24.0},  # 顾客高频说"肉馅"，补进 SKU 避免 Agent 硬猜成前腿肉
]

# 种子数据先给几条示例，正式 20~50 条在 D8 用真实问答补充
SEED_KNOWLEDGE = [
    {
        "question": "五花肉和梅花肉哪个炖汤好",
        "answer": "炖汤建议用梅花肉，肉质更嫩、脂肪分布均匀，久炖不柴；五花肉偏肥，更适合红烧和炒菜。",
        "tags": "选肉,炖汤,五花肉,梅花肉",
    },
    {
        "question": "预订后什么时候能取货",
        "answer": "当天预订次日早上取货，具体取货时间在订单确认时告知；临时急用可微信联系摊主加急。",
        "tags": "取货,预订,时间",
    },
]


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for item in SEED_PRODUCTS:
            if not db.query(Product).filter_by(name=item["name"]).first():
                db.add(Product(**item))
        for item in SEED_KNOWLEDGE:
            if not db.query(KnowledgeChunk).filter_by(question=item["question"]).first():
                db.add(KnowledgeChunk(**item))
        db.commit()
        print(f"已初始化 {len(SEED_PRODUCTS)} 个商品、{len(SEED_KNOWLEDGE)} 条知识库")
    finally:
        db.close()


if __name__ == "__main__":
    main()
