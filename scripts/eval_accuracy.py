"""量 Agent 解析准确率：读测试集 → 调真实豆包 → 对比标注 → 出报表。

运行：python scripts/eval_accuracy.py
注意：会真实调用豆包 API（31 条约几分钱），需要先配好 .env。
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal
from app.models import Product
from app.services.order_agent import parse_order

# 标注：每条消息期望的 (品名, 数量) 集合。数量单位按"斤"（按个的按个数）。
# None 表示这条不产生有效品项（如纯问句）。
EXPECTED = {
    "明天7斤中粗肉馅": [("肉馅", 7.0)],
    "后天要三斤五花肉": [("五花肉", 3.0)],
    "来一斤梅花肉，切薄片": [("梅花肉", 1.0)],
    "两个供嘴": None,  # 供嘴不在 SKU → 应进 unmatched
    "一斤里脊": [("里脊肉", 1.0)],
    "半斤圆子": None,  # 圆子不在 SKU → 应进 unmatched
    "明天早上五斤排骨剁小块": [("排骨", 5.0)],
    "来两斤后腿肉，不要皮": [("后腿肉", 2.0)],
    "今天要一斤猪肝，新鲜的": [("猪肝", 1.0)],
    "三个猪蹄，帮我剁开": [("猪蹄", 3.0)],
    "后天来四斤前腿肉馅，细一点的": [("肉馅", 4.0)],
    "半斤大肠，洗干净": None,  # 大肠不在 SKU
    "周末要十斤五花肉，切大块": [("五花肉", 10.0)],
    "来一斤半里脊，切丝": [("里脊肉", 1.5)],
    "明天要两个猪耳朵": None,  # 不在 SKU
    "给我留两斤梅花肉，不要太肥的": [("梅花肉", 2.0)],
    "一斤排骨，剁成小块那种": [("排骨", 1.0)],
    "后天早上来三斤肉馅，中粗": [("肉馅", 3.0)],  # "肉馅"映射到"肉馅"
    "来点猪蹄，要两个大的": [("猪蹄", 2.0)],
    "半斤圆子，再帮我加点葱花": None,
    "明天要一斤五花肉和两斤排骨": [("五花肉", 1.0), ("排骨", 2.0)],
    "来一斤里脊肉切薄片，炒肉用": [("里脊肉", 1.0)],
    "老样子，两斤肉馅": [("肉馅", 2.0)],
    "有没有新鲜排骨，来三斤": [("排骨", 3.0)],
    "后天要半斤猪肝一斤里脊": [("猪肝", 0.5), ("里脊肉", 1.0)],
    "来五个猪蹄，大的那种": [("猪蹄", 5.0)],
    "明天中午来两斤梅花肉，切块": [("梅花肉", 2.0)],
    "要一根排骨，磨牙用": [("排骨", 1.0)],
    "来三斤肉馅，肥瘦三七开": [("肉馅", 3.0)],
    "后天五斤排骨，帮我分成小袋装": [("排骨", 5.0)],
    "一斤五花肉切薄片，再来半斤里脊": [("五花肉", 1.0), ("里脊肉", 0.5)],
}


def load_messages() -> list[str]:
    path = Path(__file__).resolve().parent.parent / "tests" / "customer_messages.txt"
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def is_match(actual, expected) -> bool:
    """比较 (品名,数量) 集合，数量允许 0.01 误差。"""
    if expected is None:
        return not actual  # 期望进 unmatched → 实际 items 应为空
    if len(actual) != len(expected):
        return False
    for name, qty in expected:
        hit = any(a[0] == name and abs(a[1] - qty) < 0.01 for a in actual)
        if not hit:
            return False
    return True


async def main():
    db = SessionLocal()
    try:
        sku_names = list(db.query(Product.name).filter(Product.is_active.is_(True)).all())
        sku_names = [s[0] for s in sku_names]
    finally:
        db.close()

    messages = load_messages()
    print(f"测试集 {len(messages)} 条，SKU {len(sku_names)} 个：{sku_names}\n")

    correct = 0
    results = []
    for i, msg in enumerate(messages, 1):
        expected = EXPECTED.get(msg, "无标注")
        if expected == "无标注":
            print(f"[{i:2d}] ⚠️  无标注，跳过：{msg}")
            continue
        try:
            draft = await parse_order(msg, sku_names)
            actual = [(item.product_name, item.quantity) for item in draft.items]
            ok = is_match(actual, expected)
            correct += int(ok)
            flag = "✅" if ok else "❌"
            print(f"[{i:2d}] {flag} {msg}")
            if not ok:
                print(f"       期望 {expected} / 实际 {actual} / unmatched={draft.unmatched} conf={draft.confidence:.2f}")
            results.append((msg, ok))
        except Exception as e:
            print(f"[{i:2d}] ❌ {msg} → 异常：{e}")
            results.append((msg, False))

    total = len(results)
    acc = correct / total * 100 if total else 0
    print(f"\n{'='*50}")
    print(f"准确率：{correct}/{total} = {acc:.1f}%")
    print(f"{'='*50}")

    # 存结果到文件，方便贴简历
    out = Path(__file__).resolve().parent.parent / "tests" / "accuracy_report.json"
    out.write_text(
        json.dumps(
            {"accuracy": f"{acc:.1f}%", "correct": correct, "total": total,
             "details": [{"message": m, "ok": ok} for m, ok in results]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"报表已保存：{out}")


if __name__ == "__main__":
    asyncio.run(main())
