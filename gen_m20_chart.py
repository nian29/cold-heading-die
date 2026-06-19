"""
M20螺母 六工位三视图生成
输出: output/M20螺母_六工位工序图.html
"""
import os, math, json

stations = [
    {"name": "#1D", "desc": "镦球聚料", "S": 26.5, "H": 11.2, "hole": 0, "shape": "cyl"},
    {"name": "#2D", "desc": "预成形",   "S": 27.5, "H": 12.3, "hole": 0, "shape": "cyl"},
    {"name": "#3D", "desc": "冲引导孔", "S": 28.5, "H": 13.5, "hole": 11.0, "shape": "cyl-hole"},
    {"name": "#4D", "desc": "扩孔",     "S": 29.2, "H": 14.5, "hole": 15.0, "shape": "cyl-hole"},
    {"name": "#5D", "desc": "六角成形", "S": 30.0, "H": 15.2, "hole": 17.0, "shape": "hex-hole"},
    {"name": "#6D", "desc": "精整成品", "S": 30.0, "H": 16.0, "hole": 17.5, "shape": "hex-hole"},
]

# 物理验算
vol_hex = math.sqrt(3)/2 * 30**2 * 16
vol_hole = math.pi * (17.5/2)**2 * 16
vol = (vol_hex - vol_hole) * 1.02 / 1000
weight = vol * 7.85
print(f'Weight check: {weight:.1f}g')

# 表格行
table_rows = ""
for s in stations:
    hole_str = f'{s["hole"]:.1f}' if s["hole"] > 0 else '-'
    shape_cn = {'cyl': '实心圆柱', 'cyl-hole': '圆柱+孔', 'hex-hole': '六角+孔'}[s['shape']]
    vol_s = '镦粗' if s['name'] in ('#1D','#2D') else ('冲孔' if s['name']=='#3D' else ('扩孔' if s['name']=='#4D' else ('六角成形' if s['name']=='#5D' else '完成')))
    table_rows += f'<tr><td>{s["name"]}</td><td>{s["desc"]}</td><td>S={s["S"]:.1f}</td><td>H={s["H"]:.1f}</td><td>{hole_str}</td><td>{shape_cn}</td><td>{vol_s}</td></tr>\n'

# 卡片
cards = ""
draw_calls = ""
for i, s in enumerate(stations):
    S, H, hole = s['S'], s['H'], s['hole']
    hole_display = f'{hole:.1f}' if hole > 0 else '--'
    cards += f'''<div class="card">
  <div class="card-title">{s['name']} {s['desc']}</div>
  <div class="card-dims">S={S:.1f} H={H:.1f} hole={hole_display}</div>
  <canvas id="cv{i}" width="240" height="360"></canvas>
</div>'''
    draw_calls += f'drawStation("cv{i}", {S}, {H}, {hole}, "{s["shape"]}");\n'

st_json = json.dumps(stations, ensure_ascii=False)

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>M20螺母 六工位工序图</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#1a1a2e;font-family:"Microsoft YaHei",sans-serif;overflow-x:hidden;color:#ddd}}
h1{{text-align:center;padding:20px 0 5px;color:#e74c3c;font-size:22px}}
.sub{{text-align:center;color:#888;font-size:12px;margin-bottom:5px}}
.note{{text-align:center;color:#f39c12;font-size:11px;padding:5px;margin-bottom:10px}}
table{{margin:10px auto;border-collapse:collapse;font-size:11px}}
th{{background:#2a2a3e;padding:6px 8px;border:1px solid #444;color:#e74c3c}}
td{{padding:5px 8px;border:1px solid #333;text-align:center}}
.row-s{{display:flex;flex-wrap:wrap;justify-content:center;gap:16px;padding:16px}}
.card{{background:#1a1a30;border:1px solid #333;border-radius:12px;padding:14px;width:268px}}
.card-title{{color:#e74c3c;font-size:14px;font-weight:bold;margin-bottom:2px}}
.card-desc{{color:#aaa;font-size:10px;margin-bottom:8px}}
.card-dims{{color:#999;font-size:10px;line-height:1.5;margin-bottom:8px}}
canvas{{display:block;margin:0 auto;background:#111122;border-radius:8px}}
.footer{{text-align:center;color:#555;font-size:10px;padding:15px}}
</style>
</head>
<body>
<h1>M20六角螺母 冷镦工序图</h1>
<div class="sub">材料: ML08AL | 线径: 27mm | 切料: 15mm | 单重: 69g | CNP-276S</div>
<div class="note">每站显示三视图: 俯视(上) 正视(中) 侧视(下) | 红色虚线=内孔</div>

<table>
<tr><th>工位</th><th>工艺</th><th>对边S(mm)</th><th>高度H(mm)</th><th>孔径(mm)</th><th>形状</th><th>体积变化</th></tr>
{table_rows}
</table>

<div class="row-s">
{cards}
</div>

<div class="footer">工序图仅展示中间品几何形状 — 俯视/正视/侧视三视图</div>

<script>
function drawStation(canvasId, S, H, hole, shape) {{
  var c = document.getElementById(canvasId);
  var ctx = c.getContext('2d');
  var w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  var scale = 4.5;
  var cx = w/2;

  var topY = 55, midY = 165, botY = 295;
  var isHex = (shape.indexOf('hex') >= 0);
  var hasHole = (hole > 0);
  var R = S * scale / 2;
  var rHole = hole * scale / 2;

  function drawHexShape(x, y, r) {{
    ctx.beginPath();
    for (var i = 0; i < 6; i++) {{
      var a = Math.PI/6 + i * Math.PI/3;
      var px = x + r * Math.cos(a);
      var py = y + r * Math.sin(a);
      if (i == 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }}
    ctx.closePath();
  }}

  function drawOneView(label, y, R, hPx, y0, hasHole, rHole, isUpper) {{
    // bg
    ctx.fillStyle = '#444466';
    ctx.fillRect(5, y-42, w-10, 82);
    ctx.fillStyle = '#aaa';
    ctx.font = '9px "Microsoft YaHei"';
    ctx.fillText(label, 10, y-26);

    // main shape
    ctx.strokeStyle = '#ddd';
    ctx.lineWidth = 1.2;
    if (isUpper) {{
      // top view: circle or hex
      if (isHex) drawHexShape(cx, y, R);
      else {{ ctx.beginPath(); ctx.arc(cx, y, R, 0, Math.PI*2); }}
      ctx.stroke();
      if (hasHole) {{
        ctx.strokeStyle = '#e74c3c';
        ctx.setLineDash([3,3]);
        ctx.beginPath(); ctx.arc(cx, y, rHole, 0, Math.PI*2); ctx.stroke();
        ctx.setLineDash([]);
      }}
    }} else {{
      // front/side view: rectangle
      ctx.strokeRect(cx - R, y0 - hPx, R*2, hPx);
      if (hasHole) {{
        ctx.strokeStyle = '#e74c3c';
        ctx.setLineDash([4,4]);
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(cx - rHole, y0 - hPx - 3);
        ctx.lineTo(cx - rHole, y0 + 3);
        ctx.moveTo(cx + rHole, y0 - hPx - 3);
        ctx.lineTo(cx + rHole, y0 + 3);
        ctx.stroke();
        ctx.setLineDash([]);
      }}
      // dims
      ctx.fillStyle = '#aaa'; ctx.font = '8px "Microsoft YaHei"';
      ctx.fillText('S='+S.toFixed(1), cx-12, y0+18);
      if (hasHole) ctx.fillText('d='+hole.toFixed(1), cx-12, y0+30);
    }}
  }}

  var hPx = H * scale;
  var y0;

  // top view
  drawOneView('俯视', topY, R, 0, 0, hasHole, rHole, true);

  // front view
  y0 = midY + hPx/2 - 5;
  drawOneView('正视', midY, R, hPx, y0, hasHole, rHole, false);
  // H label
  var hDimX = cx + R + 12;
  ctx.strokeStyle = '#888';
  ctx.setLineDash([2,2]);
  ctx.lineWidth = 0.6;
  ctx.beginPath(); ctx.moveTo(hDimX, y0-hPx); ctx.lineTo(hDimX, y0); ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = '#aaa'; ctx.font = '8px "Microsoft YaHei"';
  ctx.fillText('H='+H.toFixed(1), hDimX+2, y0-hPx/2);

  // side view
  y0 = botY + hPx/2 - 5;
  drawOneView('侧视', botY, R, hPx, y0, hasHole, rHole, false);
}}

{draw_calls}
</script>
</body>
</html>'''

out_path = r'D:\cold_heading_die\output\M20螺母_六工位工序图.html'
with open(out_path, 'w', encoding='utf-8') as f:
    f.write(html)

print(f'OK: {out_path}')
print(f'Size: {os.path.getsize(out_path):,} bytes')
