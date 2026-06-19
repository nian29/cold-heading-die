"""
维保日历 + 备件库存 v1.0
=========================
根据开机时长/产量提醒保养节点，管理备件库存。

用法:
  python maintenance_scheduler.py check          → 检查哪些维保该做了
  python maintenance_scheduler.py done --item 周检 → 标记完成
  python maintenance_scheduler.py stock          → 查看备件库存
  python maintenance_scheduler.py stock --add 冲头SKH51_M20 --qty 5  → 入库
  python maintenance_scheduler.py stock --use 冲头SKH51_M20 --qty 1  → 出库
"""
import os
import json
from datetime import datetime, timedelta

DATA_DIR = r"D:\cold_heading_die\output\maintenance"
STATE_FILE = os.path.join(DATA_DIR, "state.json")
STOCK_FILE = os.path.join(DATA_DIR, "stock.json")


# ============================================================
# 维保计划（CNP-276S 参考表）
# ============================================================
SCHEDULE = [
    {"id": "日检", "name": "每日检查", "interval_days": 1,
     "items": ["检查油位", "检查气压0.5~0.7MPa", "检查急停按钮",
               "清理废料", "听有无异响", "查首件质量"],
     "est_min": 10},

    {"id": "周检", "name": "每周保养", "interval_days": 7,
     "items": ["清洗过滤器", "检查皮带松紧", "检查安全门联锁",
               "润滑各滑动部位", "清理电机散热片", "检查接线端子"],
     "est_min": 60},

    {"id": "月检", "name": "每月保养", "interval_days": 30,
     "items": ["换润滑油", "检查离合器间隙", "检查送料轮磨损",
               "检查剪刀刃口", "检查夹钳间隙", "紧固各地脚螺栓",
               "检查电气柜内灰尘", "校验气压表"],
     "est_min": 180},

    {"id": "季检", "name": "每季保养", "interval_days": 90,
     "items": ["检查齿轮磨损", "检查轴承间隙", "检查飞轮动平衡",
               "检查PKO杆磨损", "更换油滤", "检查变频器"],
     "est_min": 360},

    {"id": "年检", "name": "年度大修", "interval_days": 365,
     "items": ["全面拆解检查", "更换所有轴承", "检查曲轴磨损",
               "更换密封件", "检查滑块导轨", "电气系统全面检测",
               "重新校准所有传感器", "做动平衡"],
     "est_min": 2880},
]

# 推荐备件最低库存
RECOMMENDED_STOCK = {
    "冲头": 5, "凹模": 3, "剪刀": 2, "剪模": 2,
    "送料轮": 2, "夹钳块": 4, "PKO杆": 2,
    "润滑油_18L": 2, "液压油_18L": 1,
    "O型圈_套装": 1, "密封件_套装": 1,
    "急停开关": 1, "电磁阀(常见型号)": 2,
}


def load_state():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"last_done": {}, "total_runtime_hours": 0}


def save_state(state):
    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_stock():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(STOCK_FILE):
        with open(STOCK_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_stock(stock):
    with open(STOCK_FILE, 'w', encoding='utf-8') as f:
        json.dump(stock, f, ensure_ascii=False, indent=2)


def check():
    """检查哪些维保到期了"""
    state = load_state()
    today = datetime.now()
    results = []

    for item in SCHEDULE:
        last = state["last_done"].get(item["id"])
        if last:
            last_date = datetime.strptime(last, '%Y-%m-%d')
            due_date = last_date + timedelta(days=item["interval_days"])
            days_left = (due_date - today).days
        else:
            days_left = -999  # 从没做过

        status = "overdue" if days_left < 0 else "due_soon" if days_left <= 2 else "ok"
        results.append({
            **item,
            "last_done": last,
            "days_left": days_left,
            "status": status,
        })

    return results


def done(item_id):
    """标记某维保已完成"""
    state = load_state()
    state["last_done"][item_id] = datetime.now().strftime('%Y-%m-%d')
    save_state(state)
    return {"ok": True, "item": item_id, "date": state["last_done"][item_id]}


def stock_status():
    """备件库存状态（含低库存提醒）"""
    stock = load_stock()
    low_stock = []
    for name, min_qty in RECOMMENDED_STOCK.items():
        current = stock.get(name, 0)
        if current < min_qty:
            low_stock.append({"name": name, "current": current, "min": min_qty,
                              "need": min_qty - current})
    return {"stock": stock, "low_stock": low_stock}


def stock_change(name, qty_change):
    """备件入库/出库"""
    stock = load_stock()
    current = stock.get(name, 0)
    stock[name] = max(0, current + qty_change)
    save_stock(stock)
    return {"name": name, "before": current, "after": stock[name],
            "change": qty_change}


def print_check(results):
    """打印维保检查结果"""
    print("CNP-276S 维保检查\n")

    overdue = [r for r in results if r["status"] == "overdue"]
    soon = [r for r in results if r["status"] == "due_soon"]
    ok = [r for r in results if r["status"] == "ok"]

    if overdue:
        print("🔴 已过期（赶紧做！）:")
        for r in overdue:
            print(f"  {r['name']}: 上次{r['last_done']}, 过期{abs(r['days_left'])}天")
        print()

    if soon:
        print("🟡 即将到期:")
        for r in soon:
            print(f"  {r['name']}: 上次{r['last_done']}, 还剩{r['days_left']}天")
        print()

    if ok:
        print(f"🟢 正常: {len(ok)}项")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("维保日历 + 备件库存")
        results = check()
        print_check(results)
        print()
        s = stock_status()
        if s["low_stock"]:
            print("📦 低库存提醒:")
            for item in s["low_stock"]:
                print(f"  {item['name']}: 剩{item['current']}个 (最少{item['min']}) → 补{item['need']}个")
        else:
            print("📦 备件库存正常")
        sys.exit(0)

    cmd = sys.argv[1]
    kwargs = {}
    i = 2
    while i < len(sys.argv):
        if sys.argv[i].startswith('--'):
            key = sys.argv[i][2:]
            val = sys.argv[i+1] if i+1 < len(sys.argv) else "1"
            i += 2
            if val.isdigit(): val = int(val)
            kwargs[key] = val
        else:
            i += 1

    if cmd == "check":
        print_check(check())
        s = stock_status()
        if s["low_stock"]:
            print("\n📦 低库存提醒:")
            for item in s["low_stock"]:
                print(f"  {item['name']}: 补{item['need']}个")
    elif cmd == "done":
        r = done(kwargs.get("item", ""))
        print(f"✅ {r['item']} 完成，日期: {r['date']}")
    elif cmd == "stock":
        if "add" in kwargs:
            r = stock_change(kwargs["add"], kwargs.get("qty", 1))
            print(f"📥 入库: {r['name']} {r['before']}→{r['after']}")
        elif "use" in kwargs:
            r = stock_change(kwargs["use"], -kwargs.get("qty", 1))
            print(f"📤 出库: {r['name']} {r['before']}→{r['after']}")
        else:
            s = stock_status()
            print("📦 备件库存:")
            for name, qty in sorted(s["stock"].items()):
                low = " ⚠️低库存!" if any(x["name"]==name for x in s["low_stock"]) else ""
                print(f"  {name}: {qty}{low}")
