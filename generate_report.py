"""
HTML 参数报告生成器 v1.0
=========================
将工艺计算结果转换为精美的 HTML 报告页面，
替代终端 print_report()，爸爸在浏览器就能看。

特性:
  - 产品信息 + 6工位参数表（颜色标记）
  - 冷镦力进度条
  - 约束验证 ✅/❌
  - 一键打印
  - 自动嵌入 3D 查看器链接
  - 自动嵌入 DXF 预览链接

用法:
  from generate_report import generate_html_report
  generate_html_report(calc_result, output_path)
"""

import os
import json
from datetime import datetime


def generate_html_report(
    calc_result: dict,
    output_path: str = None,
    product_name: str = "冷镦产品",
    viewer_path: str = None,
    dxf_path: str = None,
    preview_path: str = None,
) -> str:
    """
    生成 HTML 参数报告。

    参数:
        calc_result: process_calculator.calculate() 的返回值
        output_path: 输出 HTML 路径（默认自动生成）
        product_name: 产品名称
        viewer_path: 3D 查看器路径（可选，用于链接）
        dxf_path: DXF 文件路径（可选）
        preview_path: 预览图路径（可选）

    返回: 输出文件路径
    """
    if output_path is None:
        out_dir = r"D:\cold_heading_die\output"
        os.makedirs(out_dir, exist_ok=True)
        output_path = os.path.join(out_dir, f"{product_name}_参数报告.html")

    p = calc_result.get("product", {})
    w = calc_result.get("wire", {})
    u = calc_result.get("upset", {})
    f = calc_result.get("force", {})
    v = calc_result.get("validation", {})
    stations = calc_result.get("stations", [])

    machine_name = p.get("machine", "CNP-276S")
    max_force = 730  # CNP-276S default
    from process_calculator import MACHINES
    if machine_name in MACHINES:
        max_force = MACHINES[machine_name]["max_force_tons"]

    force_pct = f.get("force_tons", 0) / max_force * 100 if max_force > 0 else 0

    # 构建工位表格行
    station_rows = ""
    colors = ["#e8f5e9", "#fff3e0", "#fff3e0", "#e3f2fd", "#e3f2fd", "#fce4ec"]
    for i, st in enumerate(stations):
        color = colors[i % len(colors)]
        af_str = f"{st['af']:.2f}" if st.get('af') else "—"
        ac_str = f"{st['ac']:.2f}" if st.get('ac') else "—"
        hole_str = f"φ{st['hole']:.2f}" if st.get('hole') else "—"
        delta_str = f"Δ{st['delta_s']:.2f}" if st.get('delta_s') else "—"
        h_str = f"{st.get('h_approx', '—'):.2f}" if isinstance(st.get('h_approx'), (int, float)) else "—"

        station_rows += f"""
        <tr style="background:{color}">
          <td><strong>{st['name']}</strong></td>
          <td>{st.get('desc', '')}</td>
          <td>{af_str}</td>
          <td>{ac_str}</td>
          <td>{hole_str}</td>
          <td>{delta_str}</td>
          <td>{h_str}</td>
        </tr>"""

    # 验证状态
    if v.get("ok"):
        validation_html = '<div class="status ok">✅ 所有约束验证通过</div>'
    else:
        validation_html = '<div class="status fail">❌ 存在约束不满足</div>'
        for e in v.get("errors", []):
            validation_html += f'<div class="error-msg">❌ {e}</div>'

    warnings_html = ""
    for w_msg in v.get("warnings", []):
        warnings_html += f'<div class="warning-msg">⚠️ {w_msg}</div>'

    # 链接区
    links_html = ""
    if viewer_path:
        rel = os.path.relpath(viewer_path, os.path.dirname(output_path)).replace('\\', '/')
        links_html += f'<a class="link-btn" href="{rel}" target="_blank">🔮 3D 查看器</a>'
    if dxf_path:
        links_html += f'<a class="link-btn" href="#" onclick="alert(\'请在AutoCAD中打开: {dxf_path}\')">📐 打开 DXF</a>'
    if preview_path:
        rel_p = os.path.relpath(preview_path, os.path.dirname(output_path)).replace('\\', '/')
        links_html += f'<a class="link-btn" href="{rel_p}" target="_blank">🖼️ 工序图预览</a>'

    now = datetime.now().strftime('%Y-%m-%d %H:%M')

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{product_name} - 冷镦工艺参数报告</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: "Microsoft YaHei", "SimHei", sans-serif;
    background: #f0ebe3;
    color: #2c2416;
    line-height: 1.8;
    padding: 20px;
  }}
  .report {{
    max-width: 900px;
    margin: 0 auto;
  }}

  .header {{
    background: linear-gradient(135deg, #c0392b, #e74c3c);
    color: #fff;
    padding: 30px;
    border-radius: 12px;
    text-align: center;
    margin-bottom: 20px;
  }}
  .header h1 {{ font-size: 1.8em; margin-bottom: 5px; }}
  .header .meta {{ opacity: 0.85; font-size: 0.9em; }}

  .card {{
    background: #fff;
    padding: 24px;
    border-radius: 10px;
    margin-bottom: 16px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  }}
  .card h2 {{
    color: #c0392b;
    font-size: 1.2em;
    margin-bottom: 14px;
    border-bottom: 2px solid #c0392b;
    padding-bottom: 6px;
  }}

  .kv-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 8px 24px;
  }}
  .kv {{ display:flex; justify-content:space-between; padding:4px 0; }}
  .kv .key {{ color: #888; }}
  .kv .val {{ font-weight: bold; }}

  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0;
    font-size: 0.92em;
  }}
  th {{
    background: #c0392b;
    color: #fff;
    padding: 10px 8px;
    font-weight: normal;
    text-align: center;
  }}
  td {{
    padding: 8px;
    text-align: center;
    border: 1px solid #e8d5b7;
  }}

  .force-bar {{
    height: 28px;
    background: #e8d5b7;
    border-radius: 14px;
    overflow: hidden;
    margin: 8px 0;
    position: relative;
  }}
  .force-fill {{
    height: 100%;
    border-radius: 14px;
    transition: width 0.5s;
  }}
  .force-fill.safe {{ background: linear-gradient(90deg, #27ae60, #2ecc71); }}
  .force-fill.warn {{ background: linear-gradient(90deg, #f39c12, #e67e22); }}
  .force-fill.danger {{ background: linear-gradient(90deg, #c0392b, #e74c3c); }}
  .force-label {{
    position: absolute;
    top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    color: #2c2416;
    font-weight: bold;
    font-size: 0.9em;
  }}

  .status {{ padding: 12px 16px; border-radius: 8px; margin: 8px 0; font-weight: bold; }}
  .status.ok {{ background: #d4edda; color: #155724; }}
  .status.fail {{ background: #f8d7da; color: #721c24; }}

  .error-msg {{ color: #c0392b; padding: 3px 0; }}
  .warning-msg {{ color: #e67e22; padding: 3px 0; }}

  .links {{
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin-top: 12px;
  }}
  .link-btn {{
    display: inline-block;
    padding: 12px 20px;
    background: #c0392b;
    color: #fff;
    text-decoration: none;
    border-radius: 8px;
    font-size: 0.95em;
    transition: all 0.2s;
  }}
  .link-btn:hover {{ background: #a93226; transform: translateY(-2px); }}

  .footnote {{
    text-align: center;
    color: #999;
    font-size: 0.8em;
    padding: 20px;
  }}

  @media print {{
    body {{ background: #fff; }}
    .card {{ box-shadow: none; break-inside: avoid; }}
    .links {{ display: none; }}
  }}
</style>
</head>
<body>
<div class="report">

  <div class="header">
    <h1>🔧 {product_name} 冷镦工艺参数报告</h1>
    <div class="meta">
      机器: {machine_name} &nbsp;|&nbsp; 材料: {p.get('material', '')} &nbsp;|&nbsp; {now}
    </div>
  </div>

  <!-- 产品规格 -->
  <div class="card">
    <h2>📋 产品规格</h2>
    <div class="kv-grid">
      <div class="kv"><span class="key">对边 S</span><span class="val">{p.get('S', '—')} mm</span></div>
      <div class="kv"><span class="key">高度 H</span><span class="val">{p.get('H', '—')} mm</span></div>
      <div class="kv"><span class="key">通孔 φ</span><span class="val">{p.get('hole', '—')} mm</span></div>
      <div class="kv"><span class="key">沉孔</span><span class="val">φ{p.get('cbore', 0)}×{p.get('cbore_depth', 0)} mm</span></div>
      <div class="kv"><span class="key">成品体积</span><span class="val">≈ {p.get('volume', 0):.0f} mm³</span></div>
      <div class="kv"><span class="key">材料</span><span class="val">{p.get('material', '—')}</span></div>
    </div>
  </div>

  <!-- 线材 -->
  <div class="card">
    <h2>📏 线材参数</h2>
    <div class="kv-grid">
      <div class="kv"><span class="key">推荐线径</span><span class="val">φ{w.get('wire_dia', '—')} mm</span></div>
      <div class="kv"><span class="key">线径范围</span><span class="val">φ{w.get('wire_dia_range', ['—','—'])[0]}~{w.get('wire_dia_range', ['—','—'])[1]} mm</span></div>
      <div class="kv"><span class="key">切料长度</span><span class="val">{w.get('cutoff_len', '—')} mm</span></div>
      <div class="kv"><span class="key">长径比 L/d</span><span class="val">{w.get('L_d_ratio', '—')}</span></div>
    </div>
  </div>

  <!-- 镦锻比 -->
  <div class="card">
    <h2>📐 镦锻比分析</h2>
    <div class="kv-grid">
      <div class="kv"><span class="key">镦锻比 S=h₀/d₀</span><span class="val">{u.get('upset_ratio', '—')}</span></div>
      <div class="kv"><span class="key">镦粗次数</span><span class="val">{u.get('upset_times', '—')} 次</span></div>
    </div>
    <p style="color:#888; margin-top:8px;">💡 {u.get('suggestion', '')}</p>
  </div>

  <!-- 六工位参数 -->
  <div class="card">
    <h2>⚙️ 六工位参数</h2>
    <table>
      <tr><th>工位</th><th>工序</th><th>对边 S (mm)</th><th>对角 e (mm)</th><th>孔径 φ (mm)</th><th>ΔS (mm)</th><th>H≈ (mm)</th></tr>
      {station_rows}
    </table>
    <p style="color:#888; font-size:0.85em;">⚠️ 此为初步计算值，以实际试模为准。球坯(#2D)以重量控制，不以S为准。</p>
  </div>

  <!-- 冷镦力 -->
  <div class="card">
    <h2>💪 冷镦力估算</h2>
    <div class="kv-grid">
      <div class="kv"><span class="key">估算冷镦力</span><span class="val">{f.get('force_tons', 0)} 吨 ({f.get('force_kN', 0)} kN)</span></div>
      <div class="kv"><span class="key">材料 σs</span><span class="val">{f.get('sigma_MPa', '—')} MPa</span></div>
      <div class="kv"><span class="key">机器额定力</span><span class="val">{max_force} 吨</span></div>
    </div>
    <div class="force-bar">
      <div class="force-fill {'safe' if force_pct<70 else 'warn' if force_pct<90 else 'danger'}"
           style="width:{min(force_pct, 100):.1f}%"></div>
      <div class="force-label">{force_pct:.1f}% ({f.get('force_tons', 0)}t / {max_force}t)</div>
    </div>
    {warnings_html}
  </div>

  <!-- 验证 -->
  <div class="card">
    <h2>✅ 约束验证</h2>
    {validation_html}
    {warnings_html}
  </div>

  <!-- 快捷链接 -->
  {'<div class="card"><h2>🔗 快捷链接</h2><div class="links">' + links_html + '</div></div>' if links_html else ''}

  <div class="footnote">
    <p>冷镦成形机助手 v2.0 &nbsp;|&nbsp; {now}</p>
    <p>关键参数以实际试模为准 &nbsp;|&nbsp; 🖨️ Ctrl+P 打印</p>
  </div>

</div>
</body>
</html>'''

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    file_size = os.path.getsize(output_path)
    print(f"[OK] HTML Report: {output_path} ({file_size:,} bytes)")

    # 自动在浏览器打开
    from browser_open import open_in_browser
    open_in_browser(output_path)

    return output_path


# ============================================================
# 测试
# ============================================================
if __name__ == "__main__":
    # 导入计算器测试
    import sys
    sys.path.insert(0, r"D:\cold_heading_die")
    from process_calculator import calculate

    calc = calculate(
        product_S=18.90, product_H=15.70, product_hole=10.20,
        product_cbore=14.55, product_cbore_depth=2.37,
        material="ML08AL", machine_name="CNP-276S",
    )

    generate_html_report(
        calc,
        product_name="DL-16 公制卡套螺帽",
        viewer_path=r"D:\cold_heading_die\output\3d_viewer.html",
        dxf_path=r"D:\cold_heading_die\output\HML-16AM_Process.dxf",
    )
