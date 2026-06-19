"""干净重建7工位3D——避免Python字符串拼接问题"""
import json, os

stations = [
    {"name":"线材","od_big":30.2,"od_small":30.2,"len_big":90.98,"len_small":0,"id_big":0,"id_small":0,"color":"#cc8844","desc":"φ30.2×90.98"},
    {"name":"#1D切料","od_big":30.2,"od_small":30.2,"len_big":90.98,"len_small":0,"id_big":0,"id_small":0,"color":"#cc8844","desc":"切料圆柱"},
    {"name":"#2D初镦","od_big":30.4,"od_small":25.55,"len_big":42.54,"len_small":59.04,"id_big":0,"id_small":0,"color":"#dd9955","desc":"缩径+镦粗"},
    {"name":"#3D预成形","od_big":33.9,"od_small":25.59,"len_big":37.09,"len_small":48.09,"id_big":25.59,"id_small":0,"color":"#bbaa88","desc":"引导孔"},
    {"name":"#4D成形","od_big":34.08,"od_small":25.62,"len_big":40.99,"len_small":46.98,"id_big":25.62,"id_small":0,"color":"#aaaacc","desc":"精整"},
    {"name":"#5D冲沉孔","od_big":34.23,"od_small":25.66,"len_big":40.83,"len_small":61.41,"id_big":24.08,"id_small":0,"color":"#8899bb","desc":"沉孔φ24"},
    {"name":"#6D预通孔","od_big":34.27,"od_small":25.68,"len_big":40.5,"len_small":77.0,"id_big":24.0,"id_small":0,"color":"#7788aa","desc":"预通"},
    {"name":"#7D成品","od_big":34.30,"od_small":25.70,"len_big":40.5,"len_small":77.0,"id_big":24.0,"id_small":16.0,"color":"#667799","desc":"成品✅"},
]

data_json = json.dumps(stations, ensure_ascii=False)

# 用字符串替换而非拼接
html_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>工具手柄 COP-206L 7工位</title>
<style>
*{margin:0;padding:0}body{background:#1a1a2e;overflow:hidden;font-family:"Microsoft YaHei",sans-serif}
#info{position:absolute;top:10px;left:14px;color:white;z-index:10;pointer-events:none;font-size:0.85em}
#bar{position:absolute;top:10px;right:10px;z-index:10;display:flex;gap:2px;flex-wrap:wrap;max-width:460px;justify-content:flex-end}
#bar button{background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.15);color:white;padding:4px 7px;border-radius:3px;cursor:pointer;font-size:0.65em;font-family:inherit}
#bar button:hover,#bar button.active{background:rgba(192,57,43,0.6);border-color:#c0392b}
#hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.25);font-size:0.65em}
</style>
</head>
<body>
<div id="info"><b>🔧 工具手柄</b> 20CrMo | COP-206L | <span id="dimText"></span></div>
<div id="bar"></div>
<div id="hint">🖱旋转/缩放/平移 | 1-8切换工位 | A自动播放</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"></script>
<script>
var DATA = __DATA_PLACEHOLDER__;

var scene = new THREE.Scene();
scene.background = new THREE.Color(0x1a1a2e);

var camera = new THREE.PerspectiveCamera(45, window.innerWidth/window.innerHeight, 1, 800);
camera.position.set(0, 80, 200);
camera.lookAt(0, 60, 0);

var renderer = new THREE.WebGLRenderer({antialias: true});
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;
document.body.appendChild(renderer.domElement);

var controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.minDistance = 30;
controls.maxDistance = 500;

scene.add(new THREE.AmbientLight(0x404060, 1.8));
var d1 = new THREE.DirectionalLight(0xffffff, 3);
d1.position.set(100, 200, 150);
scene.add(d1);
scene.add(new THREE.DirectionalLight(0x8899cc, 1.2).translateZ(100));

var models = [];
DATA.forEach(function(s, i) {
  var g = new THREE.Group();
  var c = new THREE.Color(s.color);
  var ob = s.od_big / 2;
  var os = s.od_small / 2;
  var lb = s.len_big || 0;
  var ls = s.len_small || 0;
  var totalL = lb + ls;
  var segs = (i <= 1) ? 48 : 6;
  var bMat = new THREE.MeshStandardMaterial({color: c, metalness: 0.85, roughness: 0.22});
  var hMat = new THREE.MeshStandardMaterial({color: 0x111122, metalness: 0.4, roughness: 0.6});

  if (ls > 0 && os > 0) {
    var sg = new THREE.CylinderGeometry(os, os, ls, segs);
    var sm = new THREE.Mesh(sg, bMat);
    sm.position.y = ls / 2;
    sm.castShadow = true;
    g.add(sm);
  }

  if (lb > 0 && ob > 0) {
    var bg = new THREE.CylinderGeometry(ob, ob, lb, segs);
    var bm = new THREE.Mesh(bg, bMat);
    bm.position.y = ls + lb / 2;
    bm.castShadow = true;
    g.add(bm);
  }

  if (ls > 0 && lb > 0 && Math.abs(ob - os) > 0.3) {
    var tg = new THREE.CylinderGeometry(os, ob, 1.5, 48);
    var tm = new THREE.Mesh(tg, bMat);
    tm.position.y = ls + 0.75;
    g.add(tm);
  }

  if (totalL > 10) {
    var cr = (lb > 0 ? ob : os) * 0.93;
    var cg = new THREE.CylinderGeometry(cr, (lb > 0 ? ob : os), 2, 48);
    var cm = new THREE.Mesh(cg, bMat);
    cm.position.y = totalL - 1;
    g.add(cm);
  }

  if (s.id_big > 0 && lb > 0) {
    var ir = s.id_big / 2;
    var ig = new THREE.CylinderGeometry(ir, ir, 30, 32);
    var im = new THREE.Mesh(ig, hMat);
    im.position.y = totalL - 15;
    g.add(im);
  }

  if (s.id_small > 0) {
    var ir2 = s.id_small / 2;
    var ig2 = new THREE.CylinderGeometry(ir2, ir2, totalL + 0.5, 32);
    var im2 = new THREE.Mesh(ig2, new THREE.MeshStandardMaterial({color: 0x0a0a1a, metalness: 0.3, roughness: 0.7}));
    im2.position.y = totalL / 2;
    g.add(im2);
  }

  g.position.x = i * 85;
  g.visible = (i === DATA.length - 1);
  scene.add(g);
  models.push(g);
});

var cx = (DATA.length - 1) * 85 / 2;
models.forEach(function(m) { m.position.x -= cx; });
controls.target.set(0, 60, 0);
controls.update();

var ci = DATA.length - 1;
function showSt(idx) {
  models.forEach(function(m, i) { m.visible = (i === idx); });
  var btns = document.querySelectorAll("#bar button");
  btns.forEach(function(b, i) { b.classList.toggle("active", i === idx); });
  ci = idx;
  var s = DATA[idx];
  document.getElementById("dimText").textContent = s.name + " " + s.desc + " | 粗φ" + s.od_big + "×" + s.len_big + " 细φ" + s.od_small + "×" + s.len_small;
}
showSt(ci);

var bar = document.getElementById("bar");
DATA.forEach(function(s, i) {
  var b = document.createElement("button");
  b.textContent = s.name;
  b.onclick = function() { showSt(i); };
  bar.appendChild(b);
});

document.addEventListener("keydown", function(e) {
  var k = parseInt(e.key);
  if (k >= 1 && k <= DATA.length) showSt(k - 1);
  if (e.key === "a" || e.key === "A") showSt((ci + 1) % DATA.length);
});

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();

window.addEventListener("resize", function() {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});
</script>
</body>
</html>"""

html = html_template.replace("__DATA_PLACEHOLDER__", data_json)

path = "D:/cold_heading_die/output/工具手柄_COP206L_7工位.html"
with open(path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"生成: {path}")
print(f"大小: {len(html)} 字符")

# 验证
print(f"DATA正确: {'var DATA = [{' in html}")
print(f"无占位符残留: {'__DATA_PLACEHOLDER__' not in html}")

from browser_open import open_in_browser
open_in_browser(path)
print("✅ 浏览器已打开")
