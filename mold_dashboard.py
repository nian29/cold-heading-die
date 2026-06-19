"""模具寿命 HTML 看板"""
import os, csv, json
from datetime import datetime
from collections import defaultdict

LOG_FILE = r"D:\cold_heading_die\output\mold_life_log.csv"
OUT_PATH = r"D:\cold_heading_die\output\模具寿命看板.html"


def generate_dashboard():
    rows = []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'r', encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))

    if not rows:
        html = '<h2 style="color:#888;text-align:center;padding:60px">No records yet.<br>Use mold_tracker.py add to log changes.</h2>'
    else:
        # Group by mold name
        by_mold = defaultdict(list)
        for r in rows:
            by_mold[r['模具名称']].append(r)

        rows_html = ''
        for name, entries in sorted(by_mold.items()):
            pieces = [int(e['已打件数']) for e in entries if e.get('已打件数', '').isdigit()]
            avg = int(sum(pieces) / len(pieces)) if pieces else 0
            last = entries[-1]
            mat = last.get('材料', '') or '—'
            coat = last.get('涂层', '') or '—'

            rows_html += f'''<tr>
<td><strong>{name}</strong></td>
<td>{len(entries)}次</td>
<td>{avg:,} 件</td>
<td>{last['已打件数']} 件</td>
<td>{mat}</td>
<td>{coat}</td>
<td>{last['换下原因']}</td>
<td>{last['日期']}</td>
</tr>'''

        html = f'''<table>
<tr><th>模具名称</th><th>更换次数</th><th>平均寿命</th><th>最近寿命</th><th>材料</th><th>涂层</th><th>最近原因</th><th>日期</th></tr>
{rows_html}
</table>'''

    full = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>模具寿命看板</title>
<style>
body{{font-family:"Microsoft YaHei",sans-serif;background:#1a1a2e;color:#ddd;padding:20px;max-width:1000px;margin:0 auto}}
h1{{color:#e74c3c;text-align:center;margin-bottom:5px}}
.sub{{text-align:center;color:#888;font-size:14px;margin-bottom:30px}}
table{{width:100%;border-collapse:collapse;font-size:14px}}
th{{background:#c0392b;color:#fff;padding:10px 8px;text-align:left;font-weight:normal}}
td{{padding:8px;border-bottom:1px solid #333}}
tr:hover{{background:rgba(255,255,255,0.03)}}
.footer{{text-align:center;color:#555;margin-top:30px;font-size:12px}}
</style></head><body>
<h1>模具寿命看板</h1>
<p class="sub">Last update: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Total: {len(rows)} records</p>
{html}
<p class="footer">mold_tracker.py | Cold Heading AI Assistant v2.0</p>
</body></html>'''

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        f.write(full)
    print(f'[OK] Dashboard: {OUT_PATH} ({len(rows)} records)')
    return OUT_PATH


if __name__ == '__main__':
    generate_dashboard()
