"""
冷镦3D渲染引擎 v1.0
====================
可靠的独立HTML 3D生成器——模板化+验证。
杜绝字符串拼接导致的JS语法错误。

用法:
  from render_engine import render
  render(models, output_path, title="产品名")

models 格式:
  [{"name":"#6D","od_big":34.3, ...}, ...]  # 台阶轴
  [{"name":"#6D","S":30,"H":18,"hole":17}, ...]  # 六角螺母
"""

import json, os, re

# ============================================================
# 已验证的Three.js 0.145 CDN模板
# ============================================================
CDN_THREE = "https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"
CDN_ORBIT = "https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"

# ============================================================
# 核心渲染模板
# ============================================================
BASE_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{title}</title>
<style>
*{margin:0;padding:0}body{background:#1a1a2e;overflow:hidden;font-family:"Microsoft YaHei",sans-serif;user-select:none}
#info{position:absolute;top:10px;left:14px;color:white;z-index:10;pointer-events:none;font-size:0.85em}
#bar{position:absolute;top:10px;right:10px;z-index:10;display:flex;gap:2px;flex-wrap:wrap;max-width:480px;justify-content:flex-end}
#bar button{background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.15);color:white;padding:4px 7px;border-radius:3px;cursor:pointer;font-size:0.65em;font-family:inherit;transition:0.2s}
#bar button:hover,#bar button.active{background:rgba(192,57,43,0.6);border-color:#c0392b}
#hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.25);font-size:0.65em;pointer-events:none}
</style>
</head>
<body>
<div id="info"><b>{title}</b> <span id="dimText"></span></div>
<div id="bar"></div>
<div id="hint">🖱旋转/缩放/平移 | 1-{n_stations}切换 | A播放 | S内腔 | X剖面</div>
<script src="{cdn_three}"></script>
<script src="{cdn_orbit}"></script>
<script>
var MODELS = {models_json};
var MODEL_TYPE = "{model_type}";

// ====== 场景 ======
var scene = new THREE.Scene();
scene.background = new THREE.Color(0x1a1a2e);
var camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 1, 800);
var renderer = new THREE.WebGLRenderer({antialias:true});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;
renderer.localClippingEnabled = true;
renderer.clippingPlanes = [];
document.body.appendChild(renderer.domElement);
var controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.minDistance = 15;
controls.maxDistance = 600;
scene.add(new THREE.AmbientLight(0x404060, 1.8));
var keyLight = new THREE.DirectionalLight(0xffffff, 3);
keyLight.position.set(150, 250, 150);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
scene.add(keyLight);
scene.add(new THREE.DirectionalLight(0x8899cc, 1.2).translateZ(100));
scene.add(new THREE.DirectionalLight(0xcc9977, 0.8).translateX(-100));

// ====== 构建模型 ======
var models = [];
var maxOD = 0, maxLen = 0;
MODELS.forEach(function(s, i) {
  var g = new THREE.Group();
  var c = new THREE.Color(s.color || "#667799");
  var segs = (i <= 1 && s.od_small === s.od_big) ? 48 : 6;
  var bMat = new THREE.MeshStandardMaterial({color: c, metalness: 0.85, roughness: 0.22});
  var hMat = new THREE.MeshStandardMaterial({color: 0x111122, metalness: 0.4, roughness: 0.6});
  var totalL = 0;

  if (MODEL_TYPE === "stepped_shaft") {
    // 台阶轴: od_big=粗端 od_small=细端 len_big=粗端长 len_small=细端长
    var ob = s.od_big / 2, os = s.od_small / 2, lb = s.len_big || 0, ls = s.len_small || 0;
    totalL = lb + ls;
    maxOD = Math.max(maxOD, s.od_big, s.od_small);
    maxLen = Math.max(maxLen, totalL);

    if (ls > 0 && os > 0) {
      var geo = new THREE.CylinderGeometry(os, os, ls, segs);
      var mesh = new THREE.Mesh(geo, bMat);
      mesh.position.y = ls / 2; mesh.castShadow = true; g.add(mesh);
    }
    if (lb > 0 && ob > 0) {
      var geo2 = new THREE.CylinderGeometry(ob, ob, lb, segs);
      var mesh2 = new THREE.Mesh(geo2, bMat);
      mesh2.position.y = ls + lb / 2; mesh2.castShadow = true; g.add(mesh2);
    }
    if (ls > 0 && lb > 0 && Math.abs(ob - os) > 0.3) {
      var taper = new THREE.CylinderGeometry(os, ob, 1.5, 48);
      g.add(new THREE.Mesh(taper, bMat)).position.y = ls + 0.75;
    }
    // 倒角
    if (totalL > 10) {
      var r = (lb > 0 ? ob : os) * 0.93;
      g.add(new THREE.Mesh(new THREE.CylinderGeometry(r, (lb>0?ob:os), 2, 48), bMat)).position.y = totalL - 1;
    }
    // 内孔 — 默认隐藏，按S键切换显示(穿透外壁)
    if (s.id_big > 0 && lb > 0) {
      var ir = s.id_big / 2;
      var hm = new THREE.Mesh(new THREE.CylinderGeometry(ir, ir, 30, 32),
        new THREE.MeshBasicMaterial({color: 0xff6644, depthTest: true, depthWrite: true, transparent: true, opacity: 0.0}));
      hm.position.y = totalL - 15; hm.userData = {isHole: true}; g.add(hm);
      var hEdge = new THREE.LineLoop(
        new THREE.BufferGeometry().setFromPoints(Array.from({length:33},function(_,j){
          var a=j/32*Math.PI*2;return new THREE.Vector3(Math.cos(a)*ir,totalL-30,Math.sin(a)*ir)})),
        new THREE.LineBasicMaterial({color:0xff6644,transparent:true,opacity:0.0}));
      hEdge.userData = {isHole: true}; g.add(hEdge);
    }
    if (s.id_small > 0) {
      var ir2 = s.id_small / 2;
      var hm2 = new THREE.Mesh(new THREE.CylinderGeometry(ir2, ir2, totalL + 1, 32),
        new THREE.MeshBasicMaterial({color: 0x44aaff, depthTest: true, depthWrite: true, transparent: true, opacity: 0.0}));
      hm2.position.y = totalL / 2; hm2.userData = {isHole: true}; g.add(hm2);
      var hEdge2 = new THREE.LineLoop(
        new THREE.BufferGeometry().setFromPoints(Array.from({length:33},function(_,j){
          var a=j/32*Math.PI*2;return new THREE.Vector3(Math.cos(a)*ir2,10,Math.sin(a)*ir2)})),
        new THREE.LineBasicMaterial({color:0x44aaff,transparent:true,opacity:0.0}));
      hEdge2.userData = {isHole: true}; g.add(hEdge2);
    }
  } else if (MODEL_TYPE === "hex_nut") {
    // 六角螺母: S=对边 H=高度 hole=孔径
    var S = s.S || 30, H = s.H || 18, hole = s.hole || 0;
    var outerR = S / 1.732;
    totalL = H; maxOD = Math.max(maxOD, S); maxLen = Math.max(maxLen, H);
    var hGeo = new THREE.CylinderGeometry(outerR, outerR, H, 6);
    g.add(new THREE.Mesh(hGeo, bMat)).position.y = H / 2;
    if (hole > 0) g.add(new THREE.Mesh(new THREE.CylinderGeometry(hole/2, hole/2, H+0.5, 32), hMat)).position.y = H / 2;
  } else if (MODEL_TYPE === "flange_nut") {
    // 法兰螺母
    var S = s.S || 18, H = s.H || 12, hole = s.hole || 10.5;
    var fd = s.flange_dia || 26, fh = s.flange_H || 4;
    var hexH = H - fh;
    totalL = H; maxOD = Math.max(maxOD, S, fd); maxLen = Math.max(maxLen, H);
    g.add(new THREE.Mesh(new THREE.CylinderGeometry(fd/2, fd/2, fh, 48),
      new THREE.MeshStandardMaterial({color: 0x7788aa, metalness: 0.8, roughness: 0.3}))).position.y = fh / 2;
    g.add(new THREE.Mesh(new THREE.CylinderGeometry(S/1.732, S/1.732, hexH, 6), bMat)).position.y = fh + hexH / 2;
    if (hole > 0) g.add(new THREE.Mesh(new THREE.CylinderGeometry(hole/2, hole/2, H+0.5, 32), hMat)).position.y = H / 2;
  }

  // 每个模型都在原点——切换工位时直接替换，始终居中
  g.position.set(0, 0, 0);
  g.visible = (i === MODELS.length - 1);
  scene.add(g);
  models.push(g);
});

// 相机位置（基于最大模型尺寸）
var dist = Math.max(maxOD * 3, maxLen * 1.8, 120);
camera.position.set(dist * 0.7, dist * 0.55, dist);
camera.lookAt(0, maxLen * 0.4, 0);
controls.target.set(0, maxLen * 0.4, 0);
controls.update();

// 地面参考
var grid = new THREE.PolarGridHelper(dist * 1.2, 32, 24, 48, 0x333344, 0x222233);
grid.position.y = -(maxLen * 0.05);
scene.add(grid);

// ====== UI ======
var ci = MODELS.length - 1;
function showSt(idx) {
  models.forEach(function(m, i) { m.visible = (i === idx); });
  var btns = document.querySelectorAll("#bar button");
  btns.forEach(function(b, i) { b.classList.toggle("active", i === idx); });
  ci = idx;
  var s = MODELS[idx];
  var parts = [];
  if (MODEL_TYPE === "stepped_shaft") parts.push("粗φ" + s.od_big + "×" + s.len_big, "细φ" + s.od_small + "×" + s.len_small);
  else if (MODEL_TYPE === "hex_nut") parts.push("S=" + s.S, "H=" + s.H, "孔φ" + s.hole);
  else if (MODEL_TYPE === "flange_nut") parts.push("S=" + s.S, "H=" + s.H, "孔φ" + s.hole, "法兰φ" + s.flange_dia);
  if (s.id_big > 0) parts.push("沉孔φ" + s.id_big);
  if (s.id_small > 0) parts.push("通孔φ" + s.id_small);
  document.getElementById("dimText").textContent = s.name + " " + (s.desc || "") + " | " + parts.join(" | ");
}
showSt(ci);

var bar = document.getElementById("bar");
MODELS.forEach(function(s, i) {
  var b = document.createElement("button");
  b.textContent = s.name;
  b.onclick = function() { showSt(i); };
  bar.appendChild(b);
});

document.addEventListener("keydown", function(e) {
  var k = parseInt(e.key);
  if (k >= 1 && k <= MODELS.length) showSt(k - 1);
  if (e.key === "a" || e.key === "A") showSt((ci + 1) % MODELS.length);
  if (e.key === "s" || e.key === "S") toggleHoles();
  if (e.key === "x" || e.key === "X") toggleSection();
});

var holesVisible = false;
var sectionVisible = false;
function toggleSection() {
  sectionVisible = !sectionVisible;
  if (sectionVisible) {
    renderer.clippingPlanes = [new THREE.Plane(new THREE.Vector3(1, 0, 0), 0.3)];
    document.getElementById("hint").textContent = "🔪 剖面模式(X轴) | 按X关闭 | 可旋转查看剖面";
  } else {
    renderer.clippingPlanes = [];
    document.getElementById("hint").textContent = holesVisible ?
      "🔍 内腔可见 | 🟠沉孔 🔵通孔 | 按X剖面 按S隐藏内腔" :
      "🖱旋转/缩放/平移 | 1-{n_stations}切换 | A播放 | S内腔 X剖面";
  }}
}
function toggleHoles() {
  holesVisible = !holesVisible;
  var currentModel = models[ci];
  if (!currentModel) return;
  currentModel.traverse(function(child) {
    if (child.userData && child.userData.isHole) {
      if (holesVisible) {
        child.material.depthTest = false;
        child.material.depthWrite = false;
        child.material.opacity = child.isLine ? 1.0 : 0.6;
      } else {
        child.material.depthTest = true;
        child.material.depthWrite = true;
        child.material.opacity = 0.0;
      }
      child.material.needsUpdate = true;
    }
  });
  document.getElementById("hint").textContent = holesVisible ?
    "🔍 内腔可见 — 🟠沉孔 🔵通孔 | 按S隐藏" :
    "🖱旋转/缩放/平移 | 1-{n_stations}切换工位 | A自动播放 | S显示内腔";
}

// ====== 动画循环 ======
function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();
window.addEventListener("resize", function() {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});
</script>
</body>
</html>"""


def render(models, output_path, title="冷镦3D", model_type="stepped_shaft"):
    """
    渲染3D模型到独立HTML文件。

    参数:
      models: 模型数据列表
      output_path: 输出HTML路径
      title: 页面标题
      model_type: "stepped_shaft" | "hex_nut" | "flange_nut"
    """
    models_json = json.dumps(models, ensure_ascii=False)

    html = BASE_TEMPLATE
    html = html.replace("{title}", title)
    html = html.replace("{models_json}", models_json)
    html = html.replace("{model_type}", model_type)
    html = html.replace("{n_stations}", str(len(models)))
    html = html.replace("{cdn_three}", CDN_THREE)
    html = html.replace("{cdn_orbit}", CDN_ORBIT)

    # 写入前验证
    errors = validate(html)
    if errors:
        raise ValueError(f"HTML验证失败: {'; '.join(errors)}")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


def validate(html):
    """验证生成的HTML"""
    errors = []
    if '<!DOCTYPE html>' not in html:
        errors.append("缺少DOCTYPE")
    if CDN_THREE not in html:
        errors.append("缺少Three.js CDN")
    if CDN_ORBIT not in html:
        errors.append("缺少OrbitControls CDN")
    if 'new THREE.Scene()' not in html:
        errors.append("缺少Scene创建")
    if 'new THREE.WebGLRenderer' not in html:
        errors.append("缺少Renderer创建")
    if 'function animate()' not in html:
        errors.append("缺少animate循环")
    if '</script>' not in html:
        errors.append("缺少script闭合标签")
    # 检查JS括号匹配
    js_match = re.search(r'<script>(.*?)</script>', html, re.DOTALL)
    if js_match:
        js = js_match.group(1)
        braces = js.count('{') - js.count('}')
        parens = js.count('(') - js.count(')')
        if braces != 0:
            errors.append(f"大括号不匹配: 多{braces}个")
        if parens != 0:
            errors.append(f"圆括号不匹配: 多{parens}个")
    return errors


if __name__ == "__main__":
    # 测试: 台阶轴
    stations = [
        {"name":"#7D成品","od_big":34.30,"od_small":25.70,"len_big":40.5,"len_small":77.0,"id_big":24.0,"id_small":16.0,"color":"#667799","desc":"成品"},
    ]
    path = render(stations, "D:/cold_heading_die/output/_render_test.html", "测试", "stepped_shaft")
    print(f"✅ {path} ({os.path.getsize(path)}B)")
    from browser_open import open_in_browser
    open_in_browser(path)
