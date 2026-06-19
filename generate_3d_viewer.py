"""
纯 Three.js 参数化 3D 查看器 v1.0
=================================
根据工艺参数直接生成可旋转的3D模型——不需要 CadQuery！

输入: 6个工位的参数 (S, H, hole)
输出: 一个独立的 HTML 文件，双击在浏览器打开即可旋转查看

用法:
  from generate_3d_viewer import generate
  generate(stations, product_name="M20螺母", output_path="output/3d.html")
"""

import os
import json
import math

LIB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "lib")
CDN_THREE = "https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"
CDN_ORBIT = "https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"

# 用本地文件（如果lib/下有的话），否则用CDN
USE_LOCAL = os.path.exists(os.path.join(LIB_DIR, "three.min.js"))


def generate(stations, product_name="冷镦产品", output_path=None,
             machine="CNP-276S", material="ML08AL"):
    """
    生成可旋转3D查看器HTML。

    参数:
      stations: 6个工位的列表 [{"name":"#1D","af":None,"hole":13.6,"h_approx":14.9}, ...]
                 af=对边S, hole=孔径, h_approx=高度
      product_name: 产品名称
      output_path: 输出HTML路径（默认 output/3d_viewer.html）
    """
    if output_path is None:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        output_path = os.path.join(out_dir, f"{product_name}_3d.html")

    # 提取6个工位的参数
    station_data = []
    for s in stations:
        af = s.get("af")  # 对边S
        hole = s.get("hole")  # 孔径
        h = s.get("h_approx", 10)  # 高度

        station_data.append({
            "name": s.get("name", "?"),
            "desc": s.get("desc", ""),
            "S": round(af, 2) if af else None,
            "hole": round(hole, 2) if hole else None,
            "H": round(h, 2),
        })

    # 找最大尺寸用于相机定位
    max_S = max((s["S"] for s in station_data if s["S"]), default=30)
    max_H = max((s["H"] for s in station_data), default=20)

    stations_json = json.dumps(station_data, ensure_ascii=False)

    three_src = CDN_THREE
    orbit_src = CDN_ORBIT
    if USE_LOCAL:
        three_src = "lib/three.min.js"
        orbit_src = "lib/OrbitControls.js"

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{product_name} — 冷镦3D查看</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#1a1a2e;overflow:hidden;font-family:"Microsoft YaHei",sans-serif;user-select:none}}
#info{{position:absolute;top:12px;left:16px;color:white;font-size:0.9em;z-index:10;pointer-events:none}}
#info h2{{font-size:1.1em;margin-bottom:4px}}
#info .dim{{opacity:0.7;font-size:0.85em}}
#toolbar{{position:absolute;top:12px;right:16px;z-index:10;display:flex;gap:6px;flex-wrap:wrap;max-width:320px;justify-content:flex-end}}
#toolbar button{{background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.15);color:white;padding:5px 10px;border-radius:4px;cursor:pointer;font-size:0.75em;font-family:inherit;transition:all 0.2s}}
#toolbar button:hover,#toolbar button.active{{background:rgba(192,57,43,0.6);border-color:#c0392b}}
#hint{{position:absolute;bottom:16px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.3);font-size:0.7em;z-index:10;pointer-events:none}}
#progress{{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);color:white;text-align:center;z-index:100}}
#progress .bar{{width:200px;height:4px;background:rgba(255,255,255,0.2);border-radius:2px;margin-top:8px;overflow:hidden}}
#progress .fill{{height:100%;background:#c0392b;border-radius:2px;width:0%;transition:width 0.3s}}
</style>
</head>
<body>

<div id="info">
  <h2>🔧 {product_name}</h2>
  <div class="dim" id="dimText">点击工位按钮切换查看</div>
</div>

<div id="toolbar" id="btnBar"></div>

<div id="hint">🖱 左键旋转 | 滚轮缩放 | 右键平移 | 1-6键切换 | <a href="javascript:exportSTL()" style="color:#e74c3c;">导出STL</a></div>

<div id="progress">
  <div>加载中...</div>
  <div class="bar"><div class="fill" id="fill"></div></div>
</div>

<script>
// 工位数据
var STATIONS = {stations_json};
var MAX_S = {max_S};
var MAX_H = {max_H};
</script>

<script src="{three_src}"></script>
<script src="{orbit_src}"></script>

<script>
// ============ 核心：从参数生成六角螺母几何体 ============
function createHexNut(S, H, hole) {{
  var group = new THREE.Group();

  // 六角柱体：CylinderGeometry(radiusTop, radiusBottom, height, 6)
  // 六角形的内切圆半径 = S / sqrt(3) ≈ S * 0.577
  // 外接圆半径 = S / sqrt(3) * 2/sqrt(3) = S * 2/3 ≈ S * 0.667
  // 实际外接圆半径 = S / 1.732
  var outerR = S / 1.732;
  if (!outerR || outerR <= 0) outerR = 10;

  var hexGeo = new THREE.CylinderGeometry(outerR, outerR, H, 6);
  var hexMat = new THREE.MeshStandardMaterial({{
    color: 0x888899,
    metalness: 0.85,
    roughness: 0.25,
  }});
  var hexMesh = new THREE.Mesh(hexGeo, hexMat);
  hexMesh.castShadow = true;
  group.add(hexMesh);

  // 中心孔（如果有）
  if (hole && hole > 0) {{
    var holeR = hole / 2;
    var holeGeo = new THREE.CylinderGeometry(holeR, holeR, H * 1.02, 32);
    var holeMat = new THREE.MeshStandardMaterial({{
      color: 0x222233,
      metalness: 0.3,
      roughness: 0.6,
    }});
    var holeMesh = new THREE.Mesh(holeGeo, holeMat);
    group.add(holeMesh);
  }}

  // 棱线高亮
  var edgeGeo = new THREE.EdgesGeometry(hexGeo, 15);
  var edgeMat = new THREE.LineBasicMaterial({{color:0xccccdd,transparent:true,opacity:0.3}});
  var edgeLine = new THREE.LineSegments(edgeGeo, edgeMat);
  group.add(edgeLine);

  return group;
}}

function createBillet(dia, len) {{
  // 切料/初成形工位：圆柱体
  var group = new THREE.Group();
  if (!dia || dia <= 0) dia = 20;
  if (!len || len <= 0) len = dia * 1.5;

  var cylGeo = new THREE.CylinderGeometry(dia/2, dia/2, len, 32);
  var cylMat = new THREE.MeshStandardMaterial({{
    color: 0xcc8844,
    metalness: 0.6,
    roughness: 0.4,
  }});
  group.add(new THREE.Mesh(cylGeo, cylMat));

  var edgeGeo = new THREE.EdgesGeometry(cylGeo, 15);
  var edgeLine = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({{color:0xffcc99,opacity:0.3,transparent:true}}));
  group.add(edgeLine);

  return group;
}}

// ============ 场景初始化 ============
var scene = new THREE.Scene();
scene.background = new THREE.Color(0x1a1a2e);
scene.fog = new THREE.Fog(0x1a1a2e, 80, 200);

var camera = new THREE.PerspectiveCamera(45, window.innerWidth/window.innerHeight, 1, 500);
camera.position.set(MAX_S * 1.8, MAX_S * 1.2, MAX_S * 1.8);
camera.lookAt(0, 0, 0);

var renderer = new THREE.WebGLRenderer({{antialias:true}});
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;
document.body.appendChild(renderer.domElement);

// OrbitControls
var controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.minDistance = 5;
controls.maxDistance = 150;
controls.target.set(0, 0, 0);
controls.update();

// 光照
var ambientLight = new THREE.AmbientLight(0x404060, 1.5);
scene.add(ambientLight);
var keyLight = new THREE.DirectionalLight(0xffffff, 3);
keyLight.position.set(MAX_S * 2, MAX_S * 3, MAX_S * 2);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.camera.near = 0.5;
keyLight.shadow.camera.far = 300;
keyLight.shadow.camera.left = -60;
keyLight.shadow.camera.right = 60;
keyLight.shadow.camera.top = 60;
keyLight.shadow.camera.bottom = -60;
scene.add(keyLight);
scene.add(new THREE.DirectionalLight(0x8899cc, 1.2).translateZ(MAX_S));
scene.add(new THREE.DirectionalLight(0xcc9977, 1.0).translateX(-MAX_S));

// 地面参考
var gridHelper = new THREE.PolarGridHelper(MAX_S * 2.5, 32, 24, 64, 0x333344, 0x222233);
gridHelper.position.y = -MAX_H * 0.8;
scene.add(gridHelper);

// 生成所有工位模型
var models = [];
STATIONS.forEach(function(s, i) {{
  var model;
  if (i === 0) {{
    // #1D 切料/初成形: 圆柱
    var dia = s.S || MAX_S * 0.85;
    model = createBillet(dia, s.H);
  }} else {{
    var useS = s.S || MAX_S;
    var useHole = s.hole || 0;
    model = createHexNut(useS, s.H, useHole);
  }}
  model.name = s.name;
  model.visible = (i === STATIONS.length - 1);  // 默认显示最后一个工位（成品）
  model.position.y = s.H / 2;  // 放在地面上
  scene.add(model);
  models.push(model);
}});

// 更新信息面板
function updateInfo(idx) {{
  var s = STATIONS[idx];
  var el = document.getElementById('dimText');
  var parts = [];
  if (s.S) parts.push('S=' + s.S + 'mm');
  parts.push('H=' + s.H + 'mm');
  if (s.hole) parts.push('φ' + s.hole + 'mm');
  el.textContent = s.name + (s.desc ? ' · ' + s.desc : '') + ' | ' + parts.join(' | ');
}}

// 切换工位
function showStation(idx) {{
  models.forEach(function(m, i) {{ m.visible = (i === idx); }});
  document.querySelectorAll('#toolbar button').forEach(function(b, i) {{
    b.classList.toggle('active', i === idx);
  }});
  updateInfo(idx);
}}

// 创建工位按钮
var btnBar = document.getElementById('toolbar');
STATIONS.forEach(function(s, i) {{
  var btn = document.createElement('button');
  btn.textContent = (i+1) + '. ' + s.name;
  btn.onclick = function() {{ showStation(i); }};
  if (i === STATIONS.length - 1) btn.classList.add('active');
  btnBar.appendChild(btn);
}});
updateInfo(STATIONS.length - 1);

// 键盘快捷键
document.addEventListener('keydown', function(e) {{
  var k = e.key;
  if (k >= '1' && k <= '6') {{
    var idx = parseInt(k) - 1;
    if (idx < STATIONS.length) showStation(idx);
  }}
  if (k === 'a' || k === 'A') {{
    // 自动旋转所有工位
    var next = (models.findIndex(function(m){{return m.visible;}}) + 1) % STATIONS.length;
    showStation(next);
  }}
}});

// 动画循环
function animate() {{
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}}

// 隐藏进度条，开始渲染
document.getElementById('progress').style.display = 'none';
animate();

// 窗口尺寸响应
window.addEventListener('resize', function() {{
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
}});

// STL导出
function exportSTL() {{
  var visibleModel = models.find(function(m){{return m.visible;}});
  if (!visibleModel) return alert('请先选择一个工位');
  var stl = toSTL(visibleModel);
  var blob = new Blob([stl], {{type:'application/octet-stream'}});
  var a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = visibleModel.name + '.stl';
  a.click();
}}

function toSTL(group) {{
  var vertices = [], faces = [], offset = 0;
  group.traverse(function(child) {{
    if (child.isMesh && child.geometry) {{
      var geo = child.geometry;
      if (geo.index !== null) geo = geo.toNonIndexed();
      var pos = geo.getAttribute('position');
      var matrix = child.matrixWorld;
      for (var i = 0; i < pos.count; i++) {{
        var v = new THREE.Vector3(pos.getX(i), pos.getY(i), pos.getZ(i));
        v.applyMatrix4(matrix);
        vertices.push(v.x, v.y, v.z);
      }}
      for (var i = 0; i < pos.count; i += 3) {{
        faces.push([offset+i, offset+i+1, offset+i+2]);
      }}
      offset += pos.count;
    }}
  }});
  if (faces.length === 0) return '';
  var header = 'solid cold_heading_part\\n';
  var body = '';
  faces.forEach(function(f) {{
    var a = [vertices[f[0]*3],vertices[f[0]*3+1],vertices[f[0]*3+2]];
    var b = [vertices[f[1]*3],vertices[f[1]*3+1],vertices[f[1]*3+2]];
    var c = [vertices[f[2]*3],vertices[f[2]*3+1],vertices[f[2]*3+2]];
    var ab = [b[0]-a[0],b[1]-a[1],b[2]-a[2]];
    var ac = [c[0]-a[0],c[1]-a[1],c[2]-a[2]];
    var nx = ab[1]*ac[2]-ab[2]*ac[1];
    var ny = ab[2]*ac[0]-ab[0]*ac[2];
    var nz = ab[0]*ac[1]-ab[1]*ac[0];
    var nl = Math.sqrt(nx*nx+ny*ny+nz*nz)||1;
    body += 'facet normal '+(nx/nl).toFixed(6)+' '+(ny/nl).toFixed(6)+' '+(nz/nl).toFixed(6)+'\\n';
    body += '  outer loop\\n';
    body += '    vertex '+a[0].toFixed(6)+' '+a[1].toFixed(6)+' '+a[2].toFixed(6)+'\\n';
    body += '    vertex '+b[0].toFixed(6)+' '+b[1].toFixed(6)+' '+b[2].toFixed(6)+'\\n';
    body += '    vertex '+c[0].toFixed(6)+' '+c[1].toFixed(6)+' '+c[2].toFixed(6)+'\\n';
    body += '  endloop\\nendfacet\\n';
  }});
  return header + body + 'endsolid cold_heading_part\\n';
}}
</script>
</body>
</html>'''

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


def generate_from_calc_result(calc_result, output_path=None):
    """从 process_calculator 的计算结果直接生成3D查看器"""
    product = calc_result.get("product", {})
    stations = calc_result.get("stations", [])
    machine = calc_result.get("machine", "CNP-276S")
    material = product.get("material", "ML08AL")

    # 推断产品名
    S = product.get("S", 30)
    if S <= 13: name = "M6-M8"
    elif S <= 17: name = "M10"
    elif S <= 19: name = "M12"
    elif S <= 22: name = "M14"
    elif S <= 24: name = "M16"
    elif S <= 27: name = "M18"
    elif S <= 32: name = "M20-M22"
    elif S <= 36: name = "M24"
    else: name = f"M{round(S/1.5)}"
    product_name = f"{name}螺母-{material}"

    return generate(stations, product_name, output_path, machine, material)


if __name__ == "__main__":
    # 用默认参数生成演示3D
    stations = [
        {"name": "#1D", "desc": "切料", "af": None, "hole": None, "h_approx": 16},
        {"name": "#2D", "desc": "预成形", "af": 29.5, "hole": None, "h_approx": 14},
        {"name": "#3D", "desc": "成形", "af": 29.6, "hole": 10, "h_approx": 13},
        {"name": "#4D", "desc": "冲孔", "af": 29.7, "hole": 14.5, "h_approx": 13},
        {"name": "#5D", "desc": "精整", "af": 29.8, "hole": 17, "h_approx": 14},
        {"name": "#6D", "desc": "成品", "af": 29.75, "hole": 17, "h_approx": 18},
    ]
    path = generate(stations, "M20螺母-ML08AL", "D:/cold_heading_die/output/M20_3d_demo.html")
    print(f"3D查看器已生成: {path}")
    print("用浏览器打开即可旋转查看")
