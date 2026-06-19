"""
模具寿命追踪器 v1.0
====================
记录每次换模具/冲头的时间、件数，分析哪种模具最耐用。

数据文件: D:/cold_heading_die/output/mold_life_log.csv

用法:
  python mold_tracker.py add "冲头 #5 SKH51 TiCN" 15000 "磨损，换新"
  python mold_tracker.py stats
  python mold_tracker.py list
"""

import os
import csv
from datetime import datetime
from collections import defaultdict

LOG_FILE = r"D:\cold_heading_die\output\mold_life_log.csv"
HEADERS = ["日期", "模具名称", "类型", "材料", "涂层", "已打件数", "换下原因", "备注"]


def init_log():
    """如果日志文件不存在，创建并写入表头"""
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(HEADERS)


def add_entry(mold_name, pieces, reason, mold_type="", material="", coating="", note=""):
    """
    记录一次模具更换。

    参数:
      mold_name: 模具名称 (如 "冲头 #5" / "#3D凹模")
      pieces:    已打件数
      reason:    换下原因 (如 "磨损" / "断裂" / "正常换规格")
      mold_type: 模具类型 (冲头/凹模/冲棒/剪模/夹仔)
      material:  材料 (SKH51/DC53/Cr12MoV/YG20C)
      coating:   涂层 (TiCN/TiAlN/TiN/无)
      note:      备注
    """
    init_log()
    today = datetime.now().strftime('%Y-%m-%d')
    with open(LOG_FILE, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow([today, mold_name, mold_type, material, coating,
                         pieces, reason, note])


def show_stats():
    """显示模具寿命统计"""
    init_log()
    rows = []
    try:
        with open(LOG_FILE, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except:
        print("日志为空或格式错误")
        return

    if not rows:
        print("还没有记录任何模具更换。")
        return

    print(f"\n{'='*70}")
    print(f"  模具寿命统计 (共 {len(rows)} 条记录)")
    print(f"{'='*70}")

    # 按模具名称分组
    by_mold = defaultdict(list)
    for r in rows:
        by_mold[r['模具名称']].append(r)

    print(f"\n{'模具名称':<20} {'换过次数':>6} {'平均寿命(件)':>12} {'最近换下原因':<15}")
    print(f"{'-'*60}")
    for name, entries in sorted(by_mold.items()):
        pieces = [int(e['已打件数']) for e in entries if e['已打件数'].isdigit()]
        avg_life = int(sum(pieces) / len(pieces)) if pieces else 0
        last_reason = entries[-1]['换下原因']
        print(f"  {name:<18} {len(entries):>6} {avg_life:>12,} {last_reason:<15}")

    # 按材料统计
    print(f"\n--- 按材料 ---")
    by_mat = defaultdict(list)
    for r in rows:
        mat = r['材料'] if r['材料'] else '未记录'
        by_mat[mat].append(r)
    for mat, entries in sorted(by_mat.items()):
        pieces = [int(e['已打件数']) for e in entries if e['已打件数'].isdigit()]
        avg = int(sum(pieces) / len(pieces)) if pieces else 0
        print(f"  {mat:<15} {len(entries)}次  平均 {avg:,} 件")

    # 按涂层统计
    print(f"\n--- 按涂层 ---")
    by_coat = defaultdict(list)
    for r in rows:
        coat = r['涂层'] if r['涂层'] else '未记录'
        by_coat[coat].append(r)
    for coat, entries in sorted(by_coat.items()):
        pieces = [int(e['已打件数']) for e in entries if e['已打件数'].isdigit()]
        avg = int(sum(pieces) / len(pieces)) if pieces else 0
        print(f"  {coat:<15} {len(entries)}次  平均 {avg:,} 件")

    # 按换下原因统计
    print(f"\n--- 换下原因分布 ---")
    by_reason = defaultdict(int)
    for r in rows:
        by_reason[r['换下原因']] += 1
    for reason, count in sorted(by_reason.items(), key=lambda x: -x[1]):
        print(f"  {reason}: {count} 次 ({count/len(rows)*100:.1f}%)")

    print(f"\n{'='*70}")


def list_entries(limit=20):
    """列出最近 N 条记录"""
    init_log()
    try:
        with open(LOG_FILE, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except:
        print("日志为空")
        return

    if not rows:
        print("还没有记录。")
        return

    print(f"\n最近 {min(limit, len(rows))} 条记录:")
    print(f"{'日期':<12} {'模具':<18} {'件数':>8} {'原因':<12} {'材料/涂层':<15}")
    print(f"{'-'*70}")
    for r in rows[-limit:]:
        mat_coat = f"{r['材料']}/{r['涂层']}" if r['材料'] else '-'
        print(f"  {r['日期']:<10} {r['模具名称']:<18} {r['已打件数']:>8} {r['换下原因']:<12} {mat_coat:<15}")


def check_reminder(threshold=50000):
    """检查哪些模具接近建议更换周期"""
    init_log()
    try:
        with open(LOG_FILE, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except:
        return []

    reminders = []
    by_mold = defaultdict(list)
    for r in rows:
        by_mold[r['模具名称']].append(r)

    for name, entries in by_mold.items():
        pieces = [int(e['已打件数']) for e in entries if e['已打件数'].isdigit()]
        if pieces:
            avg_life = sum(pieces) / len(pieces)
            last_pieces = pieces[-1]
            if last_pieces > avg_life * 0.7:
                reminders.append({
                    "name": name,
                    "avg_life": int(avg_life),
                    "last_life": last_pieces,
                    "usage_pct": int(last_pieces / avg_life * 100) if avg_life else 0,
                })

    return reminders


# ============================================================
# 命令行接口
# ============================================================
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法:")
        print("  python mold_tracker.py add <名称> <件数> <原因> [类型] [材料] [涂层]")
        print("  python mold_tracker.py stats")
        print("  python mold_tracker.py list")
        print("  python mold_tracker.py remind")
        print()
        print("示例:")
        print('  python mold_tracker.py add "#5冲头" 15000 "磨损" "冲头" "SKH51" "TiCN"')
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "add":
        if len(sys.argv) < 4:
            print("缺少参数。用法: mold_tracker.py add <名称> <件数> <原因> [类型] [材料] [涂层]")
            sys.exit(1)
        name = sys.argv[2]
        pieces = sys.argv[3]
        reason = sys.argv[4] if len(sys.argv) > 4 else ""
        mtype = sys.argv[5] if len(sys.argv) > 5 else ""
        mat = sys.argv[6] if len(sys.argv) > 6 else ""
        coat = sys.argv[7] if len(sys.argv) > 7 else ""
        add_entry(name, pieces, reason, mtype, mat, coat)
        print(f"[OK] Recorded: {name} @ {pieces} pcs ({reason})")

    elif cmd == "stats":
        show_stats()

    elif cmd == "list":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 20
        list_entries(limit)

    elif cmd == "remind":
        reminders = check_reminder()
        if reminders:
            print("\n⚠️  以下模具已接近平均寿命，请检查：")
            for r in reminders:
                print(f"  {r['name']}: 已用 {r['last_life']:,} 件 / 平均 {r['avg_life']:,} 件 ({r['usage_pct']}%)")
        else:
            print("[OK] 所有模具在正常寿命范围内")
