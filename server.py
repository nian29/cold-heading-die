"""
冷镦助手 · 统一入口服务器 v2.0
===============================
双击 START.bat → 打开浏览器 → 大按钮面板 → 点击就能算

用法: python server.py
      → 打开浏览器 http://localhost:8888
      → 按钮触发Python计算，结果直接显示在页面上
"""

import os
import sys
import json
import math
import http.server
import urllib.parse
from datetime import datetime
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import friendly_error
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

PORT = 8888
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

# ============================================================
# 工具函数：在服务器里直接调用（不走子进程）
# ============================================================
def api_calculate(data):
    """工艺计算"""
    from process_calculator import calculate as calc, print_report
    import io

    S = float(data.get("S", 30))
    H = float(data.get("H", 18))
    hole = float(data.get("hole", 17))
    material = data.get("material", "ML08AL")
    machine = data.get("machine", "CNP-276S")

    try:
        result = calc(S, H, hole, material=material, machine_name=machine)
    except Exception as e:
        return {"error": f"计算出错：{e}"}

    # 格式化输出
    v = result['validation']
    w = result['wire']
    u = result['upset']
    f = result['force']

    status = "✅ 全部通过" if v['ok'] else "❌ 有问题"
    lines = [f"<h3>{status}</h3>"]

    lines.append("<h4>📐 线材</h4>")
    lines.append(f"<p>线径 <b>φ{w['wire_dia']}mm</b>（范围 {w['wire_dia_range'][0]}~{w['wire_dia_range'][1]}mm）<br>"
                 f"切料长度 <b>{w['cutoff_len']}mm</b> | 长径比 L/d = {w['L_d_ratio']}</p>")

    lines.append("<h4>🔩 镦锻</h4>")
    lines.append(f"<p>镦锻比 <b>{u['upset_ratio']}</b> → {u['suggestion']}</p>")

    lines.append("<h4>⚙️ 冷镦力</h4>")
    maxf = 730 if machine == "CNP-276S" else 390
    ratio = f['force_tons'] / maxf * 100
    lines.append(f"<p>估算力 <b>{f['force_tons']}吨</b>（{f['force_kN']}kN）<br>"
                 f"使用率 <b>{ratio:.0f}%</b> | 材料 {material} (σs={f['sigma_MPa']}MPa)</p>")

    if v['errors'] or v['warnings']:
        lines.append("<h4>⚠️ 提醒</h4><ul>")
        for e in v['errors']:
            lines.append(f"<li style='color:red'>❌ {e}</li>")
        for w_ in v['warnings']:
            lines.append(f"<li style='color:#e67e22'>⚠️ {w_}</li>")
        lines.append("</ul>")

    # 工序表
    lines.append("<h4>📋 六工位参数</h4>")
    lines.append("<table><tr><th>工位</th><th>对边S</th><th>对角e</th><th>孔径</th><th>ΔS</th><th>H≈</th></tr>")
    for s in result['stations']:
        af = f"{s['af']:.2f}" if s['af'] else "—"
        ac = f"{s['ac']:.2f}" if s['ac'] else "—"
        ho = f"{s['hole']:.2f}" if s['hole'] else "—"
        ds = f"{s['delta_s']:.2f}" if s.get('delta_s') else "—"
        lines.append(f"<tr><td>{s['name']}</td><td>{af}</td><td>{ac}</td><td>{ho}</td><td>{ds}</td><td>{s['h_approx']:.2f}</td></tr>")
    lines.append("</table>")

    # 历史对比
    product_name = f"M{round((S-1)/1.5)}" if S >= 10 else f"S{S}"
    try:
        from feedback_db import lookup as fb_lookup
        hist = fb_lookup(product_name, material)
        if hist.get("found") and hist.get("corrections"):
            lines.append("<h4>📋 历史试模修正</h4><ul>")
            for p, d in hist["corrections"].items():
                lines.append(f"<li>上次实际{p}={d:+.2f}（自动应用）</li>")
            lines.append("</ul>")
        if hist.get("total_records", 0) > 0:
            lines.append(f"<p style='color:#888;font-size:0.85em;'>该产品共 {hist['total_records']} 次试模记录</p>")
    except Exception:
        pass

    # 3D 查看器
    viewer_path = None
    try:
        from render_engine import render
        hex_models = [{"name":s.get("name","?"),"desc":s.get("desc",""),
            "S":s.get("af") or 30,"H":s.get("h_approx",18),"hole":s.get("hole") or 0,"color":"#667799"}
            for s in result.get("stations",[])]
        viewer_path = render(hex_models, os.path.join(OUTPUT_DIR, f"{product_name}_3d.html"),
                           product_name, "hex_nut")
    except Exception:
        pass

    lines.append('<p style="color:#888;font-size:0.85em;">⚠️ 以上为理论计算，实际以试模为准</p>')
    if viewer_path:
        fname = os.path.basename(viewer_path)
        lines.append(f'<p><a href="/{fname}" target="_blank" style="color:#c0392b;font-weight:bold;font-size:1.1em;">🎯 点这里查看3D旋转模型 →</a></p>')

    return {"html": '\n'.join(lines), "viewer_path": viewer_path}


def api_diagnose(data):
    """故障诊断 - 列出症状"""
    from diagnostic_tree import DIAGNOSTIC_TREE
    node = DIAGNOSTIC_TREE.get("start", {})
    options = node.get("options", [])

    lines = ["<h4>🔍 请选择最接近的现象：</h4>"]
    for i, opt in enumerate(options):
        key = opt.get("next", "")
        sub = DIAGNOSTIC_TREE.get(key, {})
        sub_q = sub.get("question", "")
        sub_opts = sub.get("options", [])
        lines.append(f"<div style='margin:8px 0;padding:10px;background:#fff;border-radius:6px;border-left:4px solid #c0392b'>")
        lines.append(f"<strong>{i+1}. {opt['answer']}</strong>")
        if sub_q:
            lines.append(f"<p style='color:#888;font-size:0.85em;'>排查方向：{sub_q}</p>")
        for so in sub_opts:
            act = so.get("action", "")
            if isinstance(act, list):
                lines.append(f"<details style='font-size:0.85em;margin:3px 0'><summary>{so['answer']}</summary><ul>")
                for a in act:
                    lines.append(f"<li>{a}</li>")
                lines.append("</ul></details>")
            else:
                lines.append(f"<p style='font-size:0.85em;'>→ {so['answer']}: {act}</p>")
        lines.append("</div>")

    return {"html": '\n'.join(lines)}


def api_search(data):
    """搜索知识库"""
    query = data.get("q", "")
    if not query:
        return {"html": "<p>请输入搜索关键词</p>"}

    from knowledge_index import search, print_results
    results = search(query)

    if not results:
        return {"html": f"<p>未找到「{query}」相关内容。<br>试试：裂纹、材料、模具、退火、润滑</p>"}

    lines = [f"<h4>🔍 搜索「{query}」找到 {len(results)} 条：</h4>"]
    for i, (fpath, title, score) in enumerate(results[:8]):
        domain = fpath.split('/')[0] if '/' in fpath else ''
        lines.append(f"<p><b>{i+1}.</b> [{domain}] {title} <span style='color:#888;font-size:0.8em;'>(匹配度:{score})</span></p>")

    return {"html": '\n'.join(lines)}


def api_bolt(data):
    """螺栓计算"""
    from process_calculator import calculate_bolt
    head_type = data.get("type", "hex")
    head_dia = float(data.get("headD", 24))
    head_H = float(data.get("headH", 10))
    shank_dia = float(data.get("shankD", 16))
    shank_len = float(data.get("shankL", 50))
    thread_len = float(data.get("threadL", 30))
    material = data.get("material", "ML08AL")

    try:
        r = calculate_bolt(head_type, head_dia, head_H, shank_dia, shank_len,
                           thread_len=thread_len, material=material)
    except Exception as e:
        return {"error": f"计算出错：{e}"}

    v = r['validation']
    w = r['wire']
    f = r['force']

    lines = [f"<h3>{'✅' if v['ok'] else '❌'} {r['head_type']}螺栓 | {material}</h3>"]
    lines.append(f"<p>头部 D={head_dia} H={head_H} | 杆部 φ{shank_dia} L={shank_len} | 螺纹 {thread_len}mm</p>")
    lines.append(f"<p>线径 <b>φ{w['wire_dia']}mm</b> | 切料 <b>{w['cutoff_len']:.0f}mm</b> | 长径比 {w['L_d_ratio']}</p>")
    lines.append(f"<p>冷镦力 <b>{f['force_tons']}t</b> ({f['force_kN']}kN) | β={f['beta']}</p>")

    lines.append("<table><tr><th>工位</th><th>工作</th><th>D(mm)</th><th>L(mm)</th></tr>")
    for s in r['stations']:
        lines.append(f"<tr><td>{s['name']}</td><td>{s['desc']}</td>"
                    f"<td>{s.get('dia','—')}</td><td>{s.get('len','—')}</td></tr>")
    lines.append("</table>")

    if v['errors'] or v['warnings']:
        lines.append("<ul>")
        for e in v['errors']: lines.append(f"<li style='color:red'>❌ {e}</li>")
        for w_ in v['warnings']: lines.append(f"<li style='color:#e67e22'>⚠️ {w_}</li>")
        lines.append("</ul>")

    lines.append('<p style="color:#888;font-size:0.85em;">⚠️ 理论计算，以实际试模为准</p>')
    return {"html": '\n'.join(lines)}


def api_quotation(data):
    """报价计算"""
    from quotation_calculator import calculate_quotation
    S = float(data.get("S", 30))
    H = float(data.get("H", 18))
    hole = float(data.get("hole", 17))
    material = data.get("material", "ML08AL")
    qty = int(data.get("qty", 10000))
    surface = data.get("surface", "无")
    margin = float(data.get("margin", 0.20))

    try:
        q = calculate_quotation(S, H, hole, material, qty, surface, margin)
    except Exception as e:
        return {"error": f"报价计算出错：{e}"}

    c = q['costs']
    p = q['quote']

    lines = [f"<h3>{q['product']}螺母 | {material} | {qty:,}件 | {surface}</h3>"]
    lines.append("<table><tr><th>项目</th><th>金额（元）</th></tr>")
    lines.append(f"<tr><td>材料费</td><td>¥{c['material']:,.2f}</td></tr>")
    lines.append(f"<tr><td>模具摊销</td><td>¥{c['mold']:,.2f}</td></tr>")
    lines.append(f"<tr><td>表面处理</td><td>¥{c['surface']:,.2f}</td></tr>")
    lines.append(f"<tr><td>人工+电费</td><td>¥{c['labor_energy']:,.2f}</td></tr>")
    lines.append(f"<tr><td>管理费</td><td>¥{c['overhead']:,.2f}</td></tr>")
    lines.append(f"<tr style='font-weight:bold;background:#fff3cd'><td>总成本</td><td>¥{c['total_cost']:,.2f}</td></tr>")
    lines.append(f"<tr style='font-weight:bold;color:#c0392b;font-size:1.1em'><td>单件报价</td><td>¥{p['unit_price']:.4f}</td></tr>")
    lines.append(f"<tr style='font-weight:bold;color:#c0392b'><td>总报价 ({qty:,}件)</td><td>¥{p['total_price']:,.2f}</td></tr>")
    lines.append(f"<tr><td>利润 ({p['profit_margin']})</td><td>¥{p['profit']:,.2f}</td></tr>")
    lines.append("</table>")
    lines.append(f"<p style='color:#888;'>单重: {q['weight_g']}g | 千件重: {q['weight_kg_per_k']}kg</p>")

    return {"html": '\n'.join(lines)}


# API路由
def api_photos(data):
    """照片处理历史"""
    results_file = r"D:\cold_heading_die\output\photo_results\results.json"
    if not os.path.exists(results_file):
        return {"html": "<p>还没有处理过照片。</p><p>把照片放到 D:\\cold_heading_die\\incoming\\ 文件夹，会自动识别处理。</p>"}

    with open(results_file, 'r', encoding='utf-8') as f:
        results = json.load(f)

    if not results:
        return {"html": "<p>还没有处理过照片。</p>"}

    lines = [f"<h4>📸 最近处理 ({len(results)} 张)</h4>"]
    for i, r in enumerate(results[:12]):
        status_emoji = "✅" if r.get("status") == "ok" else "❌"
        lines.append(f"""<div style="background:white;margin:6px 0;padding:10px;border-radius:6px;border-left:4px solid {'#27ae60' if r.get('status')=='ok' else '#c0392b'}">
  <strong>{status_emoji} {r.get('type','?')}</strong>
  <span style="color:#888;font-size:0.8em;margin-left:8px;">{r.get('time','')}</span>
  <p style="margin:4px 0;font-size:0.9em;">{r.get('summary','')}</p>
  """)

        # 图纸照片 → 显示参数编辑框 + 计算按钮
        data = r.get("data", {})
        if r.get("category") == "drawing" and data.get("S"):
            S_val = data.get('S', '')
            H_val = data.get('H', '')
            hole_val = data.get('hole', '')
            mat_val = data.get('material', 'ML08AL')
            lines.append(f"""<div style="background:#faf6f0;padding:10px;border-radius:6px;margin-top:8px;">
  <p style="font-weight:bold;margin-bottom:6px;">✏️ 核对/修改参数：</p>
  <div style="display:flex;gap:6px;flex-wrap:wrap;">
    <span>S=<input id="editS_{i}" value="{S_val}" style="width:60px;padding:4px;border:1px solid #ddd;border-radius:4px;">mm</span>
    <span>H=<input id="editH_{i}" value="{H_val}" style="width:60px;padding:4px;border:1px solid #ddd;border-radius:4px;">mm</span>
    <span>孔=<input id="editHole_{i}" value="{hole_val}" style="width:60px;padding:4px;border:1px solid #ddd;border-radius:4px;">mm</span>
    <span>料=<input id="editMat_{i}" value="{mat_val}" style="width:70px;padding:4px;border:1px solid #ddd;border-radius:4px;"></span>
    <button onclick="recalcFromEdit({i})" style="background:#c0392b;color:white;border:none;padding:5px 12px;border-radius:4px;cursor:pointer;font-size:0.85em;">📐 重新计算</button>
  </div>
</div>""")

        # 模具 → 显示详情
        if r.get("category") == "mold" and data.get("wear_level"):
            lines.append(f"<p style='font-size:0.85em;color:#555;'>磨损: {data['wear_level']} | 建议: {data.get('recommendation','')}</p>")

        lines.append("</div>")

    return {"html": '\n'.join(lines)}


def api_upload(data):
    """接收上传图片到 incoming/"""
    # 图片数据通过 multipart 上传，在 do_POST 中特殊处理
    return {"error": "请用 multipart/form-data 上传"}


def api_photos_poll(data):
    """实时轮询：返回最新照片处理结果的时间戳"""
    results_file = r"D:\cold_heading_die\output\photo_results\results.json"
    if not os.path.exists(results_file):
        return {"latest_time": "", "count": 0}

    with open(results_file, 'r', encoding='utf-8') as f:
        results = json.load(f)

    latest = results[0]["time"] if results else ""
    return {"latest_time": latest, "count": len(results)}


def api_status(data):
    """当前处理进度"""
    status_file = r"D:\cold_heading_die\output\photo_results\_status.json"
    if not os.path.exists(status_file):
        return {"stage": "idle", "detail": "等待照片..."}
    with open(status_file, 'r', encoding='utf-8') as f:
        return json.load(f)


API_MAP = {
    "calculate": api_calculate,
    "diagnose": api_diagnose,
    "search": api_search,
    "quotation": api_quotation,
    "bolt": api_bolt,
    "photos": api_photos,
    "upload": api_upload,
    "photos_poll": api_photos_poll,
    "status": api_status,
}

# ============================================================
# HTML 面板
# ============================================================
PANEL_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>冷墩成形机助手 — CNP-276S</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:"Microsoft YaHei",sans-serif;background:#f5f0e8;min-height:100vh}
.tabs{display:flex;background:#1a1a2e;position:sticky;top:0;z-index:10}
.tab{flex:1;padding:12px 8px;text-align:center;color:rgba(255,255,255,0.6);cursor:pointer;font-size:0.85em;border-bottom:3px solid transparent;transition:all 0.2s;user-select:none}
.tab:hover,.tab.active{color:white;border-bottom-color:#c0392b;background:rgba(255,255,255,0.05)}
.tab .icon{display:block;font-size:1.3em;margin-bottom:2px}
.content{max-width:550px;margin:0 auto;padding:15px}
.card{background:white;padding:20px;border-radius:10px;margin-bottom:12px;box-shadow:0 1px 4px rgba(0,0,0,0.06)}
.input-group{margin-bottom:12px}
.input-group label{display:block;font-size:0.9em;color:#555;margin-bottom:4px;font-weight:bold}
.input-group input,.input-group select{width:100%;padding:10px 14px;border:2px solid #ddd;border-radius:8px;font-size:1em;font-family:inherit}
.input-group input:focus,.input-group select:focus{border-color:#c0392b;outline:none}
.row{display:flex;gap:10px}
.row .input-group{flex:1}
.btn{display:block;width:100%;padding:14px;background:#c0392b;color:white;border:none;border-radius:8px;font-size:1.1em;cursor:pointer;font-family:inherit;font-weight:bold;transition:background 0.2s}
.btn:hover{background:#e74c3c}
.btn.small{padding:8px 16px;font-size:0.9em;display:inline-block;width:auto}
.result{margin-top:15px;padding:15px;background:#faf6f0;border-radius:8px;min-height:40px}
.result table{width:100%;border-collapse:collapse;margin:8px 0}
.result th,.result td{border:1px solid #ddd;padding:6px 10px;text-align:left;font-size:0.9em}
.result th{background:#c0392b;color:white}
.result h3{color:#c0392b;margin-bottom:8px}
.result h4{margin:10px 0 4px;color:#444}
.loading{text-align:center;padding:20px;color:#888}
.loading::after{content:'...';animation:dots 1.5s infinite}
@keyframes dots{0%,20%{content:'.'}40%{content:'..'}60%,100%{content:'...'}}
.footer{text-align:center;color:#999;font-size:0.8em;padding:15px}
@media(max-width:400px){.tab{font-size:0.75em}.tab .icon{font-size:1.1em}}
</style>
</head>
<body>

<div class="tabs">
  <div class="tab active" onclick="switchTab('calc')"><span class="icon">📐</span>算工艺</div>
  <div class="tab" onclick="switchTab('fix')"><span class="icon">🔍</span>查毛病</div>
  <div class="tab" onclick="switchTab('quote')"><span class="icon">💰</span>报价格</div>
  <div class="tab" onclick="switchTab('search')"><span class="icon">📚</span>查知识</div>
  <div class="tab" onclick="switchTab('photos')"><span class="icon">📸</span>照片</div>
</div>

<div class="content">

<!-- 算工艺 -->
<div id="tab-calc">
  <div class="card">
    <h3 style="margin-bottom:8px;">📐 工艺参数计算</h3>
    <!-- 常用产品快捷按钮 -->
    <div style="margin-bottom:10px;display:flex;gap:4px;flex-wrap:wrap;">
      <span style="font-size:0.8em;color:#888;">快捷:</span>
      <button class="preset" onclick="preset('M6',10,5.2,5,'ML08AL')">M6</button>
      <button class="preset" onclick="preset('M8',13,6.8,6.8,'ML08AL')">M8</button>
      <button class="preset" onclick="preset('M10',17,8.4,8.5,'ML08AL')">M10</button>
      <button class="preset" onclick="preset('M12',19,10.8,10.2,'SWCH10A')">M12</button>
      <button class="preset" onclick="preset('M14',22,12.8,12,'SWCH45K')">M14</button>
      <button class="preset" onclick="preset('M16',24,14.8,14,'SWCH45K')">M16</button>
      <button class="preset" onclick="preset('M20',30,18,17,'SWCH45K')">M20</button>
      <button class="preset" onclick="preset('M24',36,21.5,20,'SCM435_退火')">M24</button>
      <button class="preset" onclick="preset('M30',46,25.6,25,'SCM435_退火')">M30</button>
    </div>
    <div class="row">
      <div class="input-group"><label>对边 S</label><input id="calcS" type="number" value="30" step="0.1"></div>
      <div class="input-group"><label>高度 H</label><input id="calcH" type="number" value="18" step="0.1"></div>
      <div class="input-group"><label>孔径 φ</label><input id="calcHole" type="number" value="17" step="0.1"></div>
    </div>
    <div class="row">
      <div class="input-group"><label>材料</label><select id="calcMat"><option>ML08AL</option><option>SWCH10A</option><option>SWCH45K</option><option>SCM435</option><option>SCM435_退火</option><option>304</option><option>304HC</option><option>10B21</option><option>H62黄铜</option><option>6061铝</option></select></div>
      <div class="input-group"><label>机型</label><select id="calcMachine"><option>CNP-276S</option><option>CBP-206I</option><option>CNP-206S</option><option>CNP-306S</option></select></div>
    </div>
    <div style="display:flex;gap:8px;margin-bottom:8px;">
      <button class="btn" onclick="doCalculate()" style="flex:1;">📐 开始计算</button>
      <button class="btn small" onclick="startVoice()" title="语音输入" style="background:#555;">🎤 语音</button>
      <button class="btn small" onclick="printResult()" title="打印结果" style="background:#555;">🖨 打印</button>
    </div>
    <div id="voiceStatus" style="font-size:0.8em;color:#27ae60;display:none;"></div>
    <div id="calcResult" class="result"></div>
  </div>

  <style>
  button.preset {{
    background:#e8e0d5;border:1px solid #ccc;border-radius:4px;padding:3px 8px;
    cursor:pointer;font-size:0.75em;font-family:inherit;transition:0.2s;
  }}
  button.preset:hover {{background:#c0392b;color:white;border-color:#c0392b;}}
  @media print {{
    body {{background:white;}}
    .tabs,.btn,.preset,#voiceStatus,button {{display:none!important;}}
    .card {{box-shadow:none;border:1px solid #ddd;break-inside:avoid;}}
    #calcResult {{display:block!important;}}
  }}
  </style>
</div>

<!-- 查毛病 -->
<div id="tab-fix" style="display:none">
  <div class="card">
    <h3 style="margin-bottom:12px;">🔍 故障诊断（52种症状）</h3>
    <button class="btn" onclick="doDiagnose()">列出所有症状</button>
    <div id="fixResult" class="result"></div>
  </div>
</div>

<!-- 报价格 -->
<div id="tab-quote" style="display:none">
  <div class="card">
    <h3 style="margin-bottom:12px;">💰 快速报价</h3>
    <div class="row">
      <div class="input-group"><label>对边 S</label><input id="quoteS" type="number" value="30"></div>
      <div class="input-group"><label>高度 H</label><input id="quoteH" type="number" value="18"></div>
      <div class="input-group"><label>孔径</label><input id="quoteHole" type="number" value="17"></div>
    </div>
    <div class="row">
      <div class="input-group"><label>材料</label><select id="quoteMat"><option>ML08AL</option><option>SWCH45K</option><option>SCM435</option><option>304</option></select></div>
      <div class="input-group"><label>数量(件)</label><input id="quoteQty" type="number" value="10000"></div>
      <div class="input-group"><label>表面处理</label><select id="quoteSurf"><option>无</option><option>白锌</option><option>彩锌</option><option>达克罗</option></select></div>
    </div>
    <button class="btn" onclick="doQuotation()">算报价</button>
    <div id="quoteResult" class="result"></div>
  </div>
</div>

<!-- 查知识 -->
<div id="tab-search" style="display:none">
  <div class="card">
    <h3 style="margin-bottom:12px;">📚 搜索知识库</h3>
    <div class="input-group">
      <input id="searchQ" placeholder="输入关键词：裂纹、材料、退火、模具..." onkeydown="if(event.key==='Enter')doSearch()">
    </div>
    <button class="btn" onclick="doSearch()">搜索</button>
    <div id="searchResult" class="result"></div>
  </div>
</div>

<!-- 照片处理 -->
<div id="tab-photos" style="display:none">
  <div class="card">
    <h3 style="margin-bottom:8px;">📸 照片自动处理</h3>
    <p style="color:#888;font-size:0.85em;margin-bottom:10px;">
      选照片上传，或放到 <b>D:\cold_heading_die\incoming\</b> 文件夹<br>
      自动识别：图纸→提取尺寸、模具→评估磨损
    </p>
    <!-- 上传区域 -->
    <div style="display:flex;gap:8px;margin-bottom:10px;">
      <input type="file" id="fileInput" accept="image/*" multiple
             onchange="uploadPhotos()"
             style="flex:1;padding:8px;border:2px dashed #ddd;border-radius:6px;font-family:inherit;">
      <button class="btn small" onclick="doPhotos()">🔄 刷新</button>
    </div>
    <div id="uploadMsg" style="font-size:0.85em;color:#27ae60;margin-bottom:8px;"></div>
    <!-- 进度条 -->
    <div id="progressBar" style="display:none;background:#faf6f0;padding:8px 12px;border-radius:6px;margin-bottom:8px;font-size:0.85em;">
      <span id="progressStage">🔄</span> <span id="progressDetail"></span>
      <span id="progressFile" style="color:#888;font-size:0.8em;"></span>
    </div>

    <!-- 处理结果 -->
    <div id="photosResult" class="result"></div>
  </div>
</div>

<div class="footer">
  冷镦成型机助手 · CNP-276S · 所有数据存本地
</div>

</div>

<script>
async function callAPI(action, data) {
  var params = new URLSearchParams(data);
  var resp = await fetch('/api/' + action, {method:'POST', body: params});
  return await resp.json();
}

function switchTab(name) {
  document.querySelectorAll('[id^="tab-"]').forEach(e => e.style.display = 'none');
  document.getElementById('tab-' + name).style.display = '';
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  event.target.closest('.tab').classList.add('active');
}

async function doCalculate() {
  var result = document.getElementById('calcResult');
  result.innerHTML = '<div class="loading">计算中</div>';
  try {
    var r = await callAPI('calculate', {
      S: document.getElementById('calcS').value,
      H: document.getElementById('calcH').value,
      hole: document.getElementById('calcHole').value,
      material: document.getElementById('calcMat').value,
      machine: document.getElementById('calcMachine').value,
    });
    result.innerHTML = r.html || ('<p style="color:red">'+ (r.error||'出错了') +'</p>');
  } catch(e) {
    result.innerHTML = '<p style="color:red">连接失败：请确认 server.py 已启动</p>';
  }
}

async function doDiagnose() {
  var result = document.getElementById('fixResult');
  result.innerHTML = '<div class="loading">加载中</div>';
  try {
    var r = await callAPI('diagnose', {});
    result.innerHTML = r.html || ('<p style="color:red">'+ (r.error||'') +'</p>');
  } catch(e) {
    result.innerHTML = '<p style="color:red">连接失败</p>';
  }
}

async function doQuotation() {
  var result = document.getElementById('quoteResult');
  result.innerHTML = '<div class="loading">计算中</div>';
  try {
    var r = await callAPI('quotation', {
      S: document.getElementById('quoteS').value,
      H: document.getElementById('quoteH').value,
      hole: document.getElementById('quoteHole').value,
      material: document.getElementById('quoteMat').value,
      qty: document.getElementById('quoteQty').value,
      surface: document.getElementById('quoteSurf').value,
    });
    result.innerHTML = r.html || ('<p style="color:red">'+ (r.error||'') +'</p>');
  } catch(e) {
    result.innerHTML = '<p style="color:red">连接失败</p>';
  }
}

async function doSearch() {
  var q = document.getElementById('searchQ').value.trim();
  if (!q) return;
  var result = document.getElementById('searchResult');
  result.innerHTML = '<div class="loading">搜索中</div>';
  try {
    var r = await callAPI('search', {q: q});
    result.innerHTML = r.html || ('<p style="color:red">'+ (r.error||'') +'</p>');
  } catch(e) {
    result.innerHTML = '<p style="color:red">连接失败</p>';
  }
}

async function doPhotos() {
  var result = document.getElementById('photosResult');
  result.innerHTML = '<div class="loading">加载中</div>';
  try {
    var r = await callAPI('photos', {});
    result.innerHTML = r.html || '<p>暂无处理记录</p>';
  } catch(e) {
    result.innerHTML = '<p style="color:red">连接失败</p>';
  }
}

async function uploadPhotos() {
  var files = document.getElementById('fileInput').files;
  if (!files.length) return;
  var msg = document.getElementById('uploadMsg');
  msg.textContent = '上传中...';
  var form = new FormData();
  for (var i = 0; i < files.length; i++) form.append('file'+i, files[i]);
  try {
    var resp = await fetch('/api/upload', {method:'POST', body: form});
    var r = await resp.json();
    if (r.ok) {
      msg.textContent = '✅ ' + r.message;
      document.getElementById('fileInput').value = '';
      // 等几秒让 watcher 处理完再刷新
      setTimeout(function() { doPhotos(); msg.textContent = ''; }, 4000);
    } else {
      msg.textContent = '❌ ' + (r.error || '上传失败');
    }
  } catch(e) {
    msg.textContent = '❌ 上传失败：' + e;
  }
}

function quickCalc(params) {
  switchTab('calc');
  var parts = params.split('&');
  parts.forEach(function(p) {
    var kv = p.split('=');
    if (kv[0] === 'S' && kv[1]) document.getElementById('calcS').value = kv[1];
    if (kv[0] === 'H' && kv[1]) document.getElementById('calcH').value = kv[1];
    if (kv[0] === 'hole' && kv[1]) document.getElementById('calcHole').value = kv[1];
    if (kv[0] === 'material' && kv[1]) document.getElementById('calcMat').value = kv[1];
  });
  setTimeout(function() { doCalculate(); }, 500);
}

function recalcFromEdit(idx) {
  switchTab('calc');
  var S = document.getElementById('editS_'+idx);
  var H = document.getElementById('editH_'+idx);
  var hole = document.getElementById('editHole_'+idx);
  var mat = document.getElementById('editMat_'+idx);
  if (S) document.getElementById('calcS').value = S.value || '';
  if (H) document.getElementById('calcH').value = H.value || '';
  if (hole) document.getElementById('calcHole').value = hole.value || '';
  if (mat) document.getElementById('calcMat').value = mat.value || 'ML08AL';
  setTimeout(function() { doCalculate(); }, 500);
}

function preset(name, S, H, hole, mat) {
  document.getElementById('calcS').value = S;
  document.getElementById('calcH').value = H;
  document.getElementById('calcHole').value = hole;
  document.getElementById('calcMat').value = mat;
  doCalculate();
}

function printResult() {
  window.print();
}

// 语音输入（Web Speech API — Chrome/Edge支持）
function startVoice() {
  var status = document.getElementById('voiceStatus');
  if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
    status.style.display = ''; status.style.color = '#c0392b';
    status.textContent = '❌ 浏览器不支持语音。请用 Chrome 或 Edge';
    return;
  }
  var Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  var rec = new Speech();
  rec.lang = 'zh-CN';
  rec.interimResults = false;
  rec.maxAlternatives = 1;

  status.style.display = ''; status.style.color = '#27ae60';
  status.textContent = '🎤 正在听...（说完自动停止）';
  rec.start();

  rec.onresult = function(e) {
    var text = e.results[0][0].transcript;
    status.textContent = '✅ 听到: ' + text;
    // 尝试从语音提取参数
    var nums = text.match(/[\d.]+/g);
    if (nums && nums.length >= 1) document.getElementById('calcS').value = nums[0];
    if (nums && nums.length >= 2) document.getElementById('calcH').value = nums[1];
    if (nums && nums.length >= 3) document.getElementById('calcHole').value = nums[2];
    // 材料
    if (/ML08/i.test(text)) document.getElementById('calcMat').value = 'ML08AL';
    if (/45K|SWCH45/i.test(text)) document.getElementById('calcMat').value = 'SWCH45K';
    if (/SCM|435/i.test(text)) document.getElementById('calcMat').value = 'SCM435';
    if (/304|不锈钢/i.test(text)) document.getElementById('calcMat').value = '304';
    setTimeout(function() { doCalculate(); status.style.display = 'none'; }, 500);
  };

  rec.onerror = function(e) {
    status.style.color = '#c0392b';
    status.textContent = '❌ 没听清，请重试或手动输入';
    setTimeout(function() { status.style.display = 'none'; }, 2500);
  };
}

// 自动轮询照片结果 + 进度
var photoPollTimer = null;
var stageEmoji = {'idle':'⏳','classifying':'🔍','analyzing':'🤖','calculating':'🧮','generating_3d':'🎯','done':'✅'};
function startPhotoPoll() {
  if (photoPollTimer) return;
  photoPollTimer = setInterval(async function() {
    try {
      // 进度
      var s = await callAPI('status', {});
      if (s && s.current) {
        var bar = document.getElementById('progressBar');
        var stage = document.getElementById('progressStage');
        var detail = document.getElementById('progressDetail');
        var fileEl = document.getElementById('progressFile');
        if (bar) bar.style.display = '';
        if (stage) stage.textContent = (stageEmoji[s.current.stage] || '🔄') + ' ' + s.current.stage;
        if (detail) detail.textContent = s.current.detail || '';
        if (fileEl) fileEl.textContent = ' | ' + (s.current.file || '');
        if (s.current.stage === 'done') {
          setTimeout(function() { if (bar) bar.style.display = 'none'; }, 5000);
        }
      }
      // 新结果
      var r = await callAPI('photos_poll', {});
      var last = r.latest_time;
      var cur = sessionStorage.getItem('lastPhotoTime') || '';
      if (last && last !== cur) {
        sessionStorage.setItem('lastPhotoTime', last);
        var tab = document.getElementById('tab-photos');
        if (tab && tab.style.display !== 'none') doPhotos();
      }
    } catch(e) {}
  }, 3000);
}
startPhotoPoll();
</script>
</body>
</html>"""


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self._serve_html(PANEL_HTML)
        elif self.path.startswith('/api/'):
            self._api_error("API 请用 POST")
        else:
            super().do_GET()

    def do_POST(self):
        # 图片上传：multipart/form-data
        if self.path == '/api/upload':
            content_type = self.headers.get('Content-Type', '')
            if 'multipart/form-data' in content_type:
                self._handle_upload()
                return

        if self.path.startswith('/api/'):
            action = self.path[5:]
            if action not in API_MAP:
                self._api_error(f"未知操作: {action}")
                return

            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length).decode('utf-8') if length else ''
            data = urllib.parse.parse_qs(body)
            params = {k: v[0] for k, v in data.items()}

            try:
                result = API_MAP[action](params)
            except Exception as e:
                emsg = str(e)
                if any(k in emsg for k in ('GLM','API','Connection','timeout','Rate','429','500','503')):
                    result = {"error": f"图片识别暂不可用。\n可手动输入参数计算，不影响工艺功能。"}
                else:
                    result = {"error": friendly_error(e, action)}

            self._serve_json(result)
        else:
            self._api_error("404")

    def _handle_upload(self):
        """处理图片上传，保存到 incoming/"""
        import cgi, io
        incoming = r"D:\cold_heading_die\incoming"
        os.makedirs(incoming, exist_ok=True)

        content_type = self.headers.get('Content-Type')
        content_length = int(self.headers.get('Content-Length', 0))

        # 用 cgi 解析 multipart
        body = self.rfile.read(content_length)
        environ = {
            'REQUEST_METHOD': 'POST',
            'CONTENT_TYPE': content_type,
            'CONTENT_LENGTH': str(content_length),
        }
        fs = cgi.FieldStorage(io.BytesIO(body), environ=environ)

        saved = []
        for key in fs:
            item = fs[key]
            if item.filename:
                fname = item.filename
                # 安全文件名
                import re as _re
                fname = _re.sub(r'[\\/:*?"<>|]', '_', fname)
                fpath = os.path.join(incoming, fname)
                with open(fpath, 'wb') as f:
                    f.write(item.file.read())
                saved.append(fname)

        self._serve_json({"ok": True, "saved": saved, "message": f"已接收 {len(saved)} 张照片，稍后刷新查看结果"})

    def _serve_html(self, html):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))

    def _serve_json(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def _api_error(self, msg):
        self._serve_json({"error": msg})

    def log_message(self, format, *args):
        print(f"  {datetime.now().strftime('%H:%M:%S')} {args[0]}")


def main():
    import socket
    host = socket.gethostbyname(socket.gethostname())

    print("=" * 50)
    print("  冷镦成型机助手 v2.0")
    print("  " + "=" * 46)
    print(f"  📱 请打开浏览器访问: http://localhost:{PORT}")
    print(f"  📱 手机访问: http://{host}:{PORT}")
    print(f"  💡 电脑和手机连同一个WiFi才能用手机访问")
    print(f"  🛑 按 Ctrl+C 停止")
    print()

    server = http.server.HTTPServer(("0.0.0.0", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.shutdown()


if __name__ == "__main__":
    main()
