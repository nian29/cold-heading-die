"""
生产日志 v1.0
=============
记录每日生产数据、自动统计、异常检测。

用法:
  python daily_logger.py log --date 2026-06-19 --product M20 --qty 8000 --scrap 120 --hours 8 --operator 老张
  python daily_logger.py stats --month 6        → 月度统计
  python daily_logger.py report --week           → 本周报告
"""

import os
import json
import csv
from datetime import datetime, timedelta

LOG_DIR = r"D:\cold_heading_die\output\logs"
LOG_FILE = os.path.join(LOG_DIR, "daily_log.csv")


def ensure_log():
    os.makedirs(LOG_DIR, exist_ok=True)
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(["date", "product", "material", "qty", "scrap", "scrap_rate",
                        "hours", "speed_avg", "operator", "stop_reason", "notes"])


def log_day(date, product, material="ML08AL", qty=0, scrap=0,
            hours=8, speed_avg=0, operator="", stop_reason="", notes=""):
    """记录一天的生产数据"""
    ensure_log()
    scrap_rate = round(scrap / qty * 100, 2) if qty > 0 else 0
    if not speed_avg and hours > 0:
        speed_avg = round(qty / (hours * 60), 1)

    with open(LOG_FILE, 'a', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow([date, product, material, qty, scrap, scrap_rate,
                    hours, speed_avg, operator, stop_reason, notes])

    return {"date": date, "product": product, "qty": qty, "scrap": scrap,
            "scrap_rate": scrap_rate, "speed_avg": speed_avg}


def stats(month=None, week=False):
    """统计产量"""
    if not os.path.exists(LOG_FILE):
        return {"error": "还没有生产记录"}

    rows = []
    with open(LOG_FILE, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    now = datetime.now()

    # 按月份过滤
    if month:
        year = str(datetime.now().year)
        rows = [r for r in rows if r['date'].startswith(f'{year}-{month:02d}')]
    # 按本周过滤
    if week:
        monday = now - timedelta(days=now.weekday())
        rows = [r for r in rows if r['date'] >= monday.strftime('%Y-%m-%d')]

    if not rows:
        return {"error": "没有匹配的生产记录"}

    total_qty = sum(int(r.get('qty', 0)) for r in rows)
    total_scrap = sum(int(r.get('scrap', 0)) for r in rows)
    total_hours = sum(float(r.get('hours', 8)) for r in rows)
    days = len(set(r['date'] for r in rows))

    return {
        "days": days,
        "total_qty": total_qty,
        "total_scrap": total_scrap,
        "scrap_rate": round(total_scrap / total_qty * 100, 2) if total_qty > 0 else 0,
        "total_hours": total_hours,
        "avg_daily_qty": round(total_qty / days) if days > 0 else 0,
        "avg_speed": round(total_qty / (total_hours * 60), 1) if total_hours > 0 else 0,
        "products": list(set(r['product'] for r in rows)),
    }


def report(period="week"):
    """生成生产报告 HTML"""
    s = stats(week=(period == "week"))

    if "error" in s:
        return s

    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    label = "本周" if period == "week" else "本月"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{label}生产报告</title>
<style>
  body {{ font-family:"Microsoft YaHei",sans-serif; max-width:600px; margin:20px auto; padding:20px; background:#f5f0e8; }}
  .card {{ background:white; padding:20px; border-radius:8px; margin-bottom:15px; box-shadow:0 2px 8px rgba(0,0,0,0.06); }}
  h1 {{ color:#c0392b; }}
  .big {{ font-size:2em; font-weight:bold; color:#c0392b; }}
  .ok {{ color:#27ae60; }} .warn {{ color:#e67e22; }} .bad {{ color:#c0392b; }}
  table {{ width:100%; border-collapse:collapse; margin-top:10px; }}
  th,td {{ border:1px solid #ddd; padding:8px 12px; text-align:left; }}
  th {{ background:#c0392b; color:white; }}
</style></head>
<body>
<h1>📊 {label}生产报告</h1>
<p>生成时间: {now}</p>

<div class="card">
  <h2>总体数据</h2>
  <p>生产天数: <strong>{s['days']}</strong> 天</p>
  <p>总产量: <span class="big">{s['total_qty']:,}</span> 件</p>
  <p>日均产量: <strong>{s['avg_daily_qty']:,}</strong> 件/天</p>
  <p>平均速度: <strong>{s['avg_speed']}</strong> 件/分钟</p>
</div>

<div class="card">
  <h2>质量数据</h2>
  <p>总废品: <strong>{s['total_scrap']:,}</strong> 件</p>
  <p>废品率: <strong class="{'ok' if s['scrap_rate']<2 else 'warn' if s['scrap_rate']<5 else 'bad'}">{s['scrap_rate']}%</strong></p>
  <p>{'✅ 正常' if s['scrap_rate']<2 else '⚠️ 偏高' if s['scrap_rate']<5 else '❌ 严重超标！请检查！'}</p>
</div>

<div class="card">
  <h2>生产产品</h2>
  <p>{', '.join(s['products'])}</p>
</div>
</body></html>"""

    out_path = os.path.join(LOG_DIR, f"{label}生产报告.html")
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(html)
    return {"report": out_path, "stats": s}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法:")
        print("  python daily_logger.py log --date 2026-06-19 --product M20 --qty 8000")
        print("  python daily_logger.py stats --month 6")
        print("  python daily_logger.py report --week")
        sys.exit(0)

    cmd = sys.argv[1]
    kwargs = {}
    i = 2
    while i < len(sys.argv):
        if sys.argv[i].startswith('--'):
            key = sys.argv[i][2:]
            val = sys.argv[i+1] if i+1 < len(sys.argv) else "1"
            i += 2
            # 类型转换
            if val.isdigit():
                val = int(val)
            elif val.replace('.','').isdigit():
                val = float(val)
            kwargs[key] = val
        else:
            i += 1

    if cmd == "log":
        r = log_day(**kwargs)
        print(f"✅ 已记录: {r}")
    elif cmd == "stats":
        r = stats(**kwargs)
        if "error" in r:
            print(r["error"])
        else:
            for k, v in r.items():
                print(f"  {k}: {v}")
    elif cmd == "report":
        r = report(kwargs.get("period", "week"))
        if "error" in r:
            print(r["error"])
        else:
            print(f"✅ 报告已生成: {r['report']}")
