"""
试模反馈数据库 v1.0
===================
每次计算后试模 → 记录实际值 → 下次算同规格自动用修正值

用法:
  python feedback_db.py save --product M20 --S 30.0 --wire_calc 28.0 --wire_actual 27.5
  python feedback_db.py lookup --product M20 --material SWCH45K
  python feedback_db.py stats
"""

import os
import json
from datetime import datetime

DB_DIR = r"D:\cold_heading_die\output\feedback"
DB_FILE = os.path.join(DB_DIR, "feedback.json")


def ensure_db():
    os.makedirs(DB_DIR, exist_ok=True)
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump({"records": [], "corrections": {}}, f, ensure_ascii=False, indent=2)


def load_db():
    ensure_db()
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_db(db):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)


def save_feedback(product, material, machine, calc_values, actual_values, notes=""):
    """
    存一条试模反馈。

    calc_values: {"wire_dia": 28.0, "force_tons": 86.0, ...}
    actual_values: {"wire_dia": 27.5, "speed": 45, "notes": "线径减0.5后六角更清"}
    """
    db = load_db()
    record = {
        "date": datetime.now().strftime('%Y-%m-%d %H:%M'),
        "product": product,
        "material": material,
        "machine": machine,
        "calculated": calc_values,
        "actual": actual_values,
        "notes": notes,
    }
    db["records"].insert(0, record)  # 最新的在前面

    # 更新修正表
    key = f"{product}|{material}"
    if key not in db["corrections"]:
        db["corrections"][key] = {}

    for param, calc_val in calc_values.items():
        if param in actual_values and isinstance(calc_val, (int, float)):
            delta = actual_values[param] - calc_val
            if param not in db["corrections"][key]:
                db["corrections"][key][param] = []
            db["corrections"][key][param].append({
                "date": record["date"],
                "delta": round(delta, 3),
            })
            # 只保留最近10次
            if len(db["corrections"][key][param]) > 10:
                db["corrections"][key][param] = db["corrections"][key][param][-10:]

    save_db(db)
    return record


def lookup(product, material=None):
    """查某产品的历史修正值"""
    db = load_db()

    # 匹配产品
    records = [r for r in db["records"] if product.upper() in r["product"].upper()]
    if material:
        records = [r for r in records if material in r.get("material", "")]

    if not records:
        return {"found": False, "message": f"还没有 {product} {material or ''} 的试模记录"}

    # 计算推荐修正值
    key = f"{product}|{material}" if material else None
    corrections = {}
    if key and key in db["corrections"]:
        for param, deltas in db["corrections"][key].items():
            avg_delta = sum(d["delta"] for d in deltas) / len(deltas)
            corrections[param] = round(avg_delta, 3)

    return {
        "found": True,
        "product": product,
        "material": material,
        "total_records": len(records),
        "latest": records[0] if records else None,
        "corrections": corrections,  # 推荐修正量
        "recent_5": records[:5],
    }


def apply_correction(calc_result, product, material):
    """将历史修正值应用到计算结果"""
    result = lookup(product, material)
    if not result["found"] or not result["corrections"]:
        return calc_result, []

    applied = []
    for param, delta in result["corrections"].items():
        # 在calc_result中查找并修正
        if "wire" in calc_result and param == "wire_dia":
            old = calc_result["wire"]["wire_dia"]
            calc_result["wire"]["wire_dia"] = round(old + delta, 2)
            applied.append(f"线径 {old}→{calc_result['wire']['wire_dia']} (修正{delta:+.2f})")

    return calc_result, applied


def stats():
    """反馈统计"""
    db = load_db()
    records = db["records"]

    if not records:
        return {"total": 0}

    products = list(set(r["product"] for r in records))
    materials = list(set(r.get("material", "") for r in records))

    return {
        "total": len(records),
        "products": products,
        "materials": materials,
        "first_date": records[-1]["date"] if records else "",
        "last_date": records[0]["date"] if records else "",
        "correction_keys": list(db["corrections"].keys()),
    }


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        s = stats()
        print(f"试模反馈数据库: {s['total']} 条记录")
        if s['total'] > 0:
            print(f"产品: {', '.join(s['products'])}")
            print(f"有修正记录: {len(s['correction_keys'])} 个产品")
        else:
            print("还没有记录。用法:")
            print("  保存: python feedback_db.py save --product M20 --S 30.0 --wire_calc 28.0 --wire_actual 27.5")
            print("  查询: python feedback_db.py lookup --product M20 --material SWCH45K")
        sys.exit(0)

    cmd = sys.argv[1]
    kwargs = {}
    i = 2
    while i < len(sys.argv):
        if sys.argv[i].startswith('--'):
            key = sys.argv[i][2:]
            val = sys.argv[i+1] if i+1 < len(sys.argv) else ""
            try:
                if '.' in val: val = float(val)
                elif val.isdigit(): val = int(val)
            except: pass
            kwargs[key] = val
            i += 2
        else:
            i += 1

    if cmd == "save":
        calc = {}
        actual = {}
        for k, v in kwargs.items():
            if k.startswith("calc_"):
                calc[k[5:]] = v
            elif k.startswith("actual_"):
                actual[k[7:]] = v
        product = kwargs.get("product", "未知")
        material = kwargs.get("material", "ML08AL")
        r = save_feedback(product, material, kwargs.get("machine", "CNP-276S"),
                         calc, actual, kwargs.get("notes", ""))
        print(f"✅ 已记录: {r['product']} {r['material']}")

    elif cmd == "lookup":
        r = lookup(kwargs.get("product", ""), kwargs.get("material"))
        if r["found"]:
            print(f"{r['product']} {r['material'] or ''}: {r['total_records']}条记录")
            if r["corrections"]:
                print("推荐修正值:")
                for p, d in r["corrections"].items():
                    print(f"  {p}: {'+' if d>0 else ''}{d}")
            print(f"最近: {r['latest']['date']}")
        else:
            print(r["message"])

    elif cmd == "stats":
        s = stats()
        print(json.dumps(s, ensure_ascii=False, indent=2))
