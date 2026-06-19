"""生成最终3D——使用已验证的for循环模式"""
import json, os

stations = [
    {'name':'线材','od_big':28.5,'od_small':28.5,'len_big':390.98,'len_small':0,'id_big':0,'id_small':0,'color':'#cc8844','desc':'φ28.5x390.98 20CrMo'},
    {'name':'#1D切料','od_big':30.2,'od_small':30.2,'len_big':90.98,'len_small':0,'id_big':0,'id_small':0,'color':'#cc8844','desc':'φ30.2x90.98'},
    {'name':'#2D初镦','od_big':33.9,'od_small':25.55,'len_big':42.54,'len_small':48.09,'id_big':30.5,'id_small':0,'color':'#dd9955','desc':'阶梯+90倒角 内阶φ30.5'},
    {'name':'#3D预成形','od_big':34.08,'od_small':25.62,'len_big':40.99,'len_small':46.98,'id_big':0,'id_small':0,'color':'#bbaa88','desc':'90锥度 外形精整'},
    {'name':'#4D冲沉孔','od_big':34.23,'od_small':25.68,'len_big':40.83,'len_small':61.41,'id_big':24.48,'id_small':0,'color':'#8899bb','desc':'沉孔φ24.48x深30'},
    {'name':'#5D扩孔','od_big':34.30,'od_small':25.70,'len_big':40.5,'len_small':127.49,'id_big':20.0,'id_small':0,'color':'#7788aa','desc':'扩孔至φ20'},
    {'name':'#6D成品','od_big':34.35,'od_small':25.75,'len_big':40.5,'len_small':129.5,'id_big':24.48,'id_small':16.0,'color':'#667799','desc':'通孔φ16 总长129.5'},
]

DATA_JSON = json.dumps(stations, ensure_ascii=False)

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>工具手柄 CBP-20G</title>
<style>
*{margin:0;padding:0}body{background:#2c2416;overflow:hidden;font-family:"Microsoft YaHei",sans-serif}
#info{position:absolute;top:10px;left:14px;color:white;z-index:10;pointer-events:none;font-size:0.85em}
#bar{position:absolute;top:10px;right:10px;z-index:10;display:flex;gap:2px;flex-wrap:wrap;max-width:480px;justify-content:flex-end}
#bar button{background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.12);color:white;padding:4px 7px;border-radius:3px;cursor:pointer;font-size:0.65em;font-family:inherit}
#bar button:hover,#bar button.active{background:rgba(192,57,43,0.6);border-color:#c0392b}
#hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.25);font-size:0.65em;pointer-events:none}
</style>
</head>
<body>
<div id="info"><b>工具手柄 CBP-20G</b> <span id="dimText"></span></div>
<div id="bar"></div>
<div id="hint">🖱旋转/缩放/平移 | 1-7切换工位 | S显示内腔 | X剖面</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"></script>
<script>
var DATA = __DATA__;

var scene = new THREE.Scene();
scene.background = new THREE.Color(0x2c2416);
var camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 1, 800);
camera.position.set(120, 80, 180);
camera.lookAt(0, 50, 0);
var renderer = new THREE.WebGLRenderer({antialias: true});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.localClippingEnabled = true;
document.body.appendChild(renderer.domElement);
var globalClipPlanes = [];
var controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 50, 0);
controls.update();

scene.add(new THREE.AmbientLight(0x404060, 2));
var dl = new THREE.DirectionalLight(0xffffff, 3);
dl.position.set(120, 250, 120);
dl.castShadow = true;
dl.shadow.mapSize.set(1024, 1024);
scene.add(dl);

var models = [];
for (var i = 0; i < DATA.length; i++) {
  var s = DATA[i];
  var g = new THREE.Group();
  var c = new THREE.Color(s.color || "#667799");
  var ob = s.od_big / 2;
  var os = s.od_small / 2;
  var lb = s.len_big || 0;
  var ls = s.len_small || 0;
  var totalL = lb + ls;
  var bMat = new THREE.MeshStandardMaterial({color: c, metalness: 0.85, roughness: 0.22, clipPlanes: globalClipPlanes, clipShadows: true, side: THREE.DoubleSide});

  if (ls > 0 && os > 0) {
    var geo = new THREE.CylinderGeometry(os, os, ls, 6);
    var mesh = new THREE.Mesh(geo, bMat);
    mesh.position.y = ls / 2;
    mesh.castShadow = true;
    g.add(mesh);
  }
  if (lb > 0 && ob > 0) {
    var geo2 = new THREE.CylinderGeometry(ob, ob, lb, 6);
    var mesh2 = new THREE.Mesh(geo2, bMat);
    mesh2.position.y = ls + lb / 2;
    mesh2.castShadow = true;
    g.add(mesh2);
  }
  if (ls > 0 && lb > 0 && Math.abs(ob - os) > 0.3) {
    var taper = new THREE.CylinderGeometry(os, ob, 1.5, 48);
    g.add(new THREE.Mesh(taper, bMat)).position.y = ls + 0.75;
  }
  if (totalL > 10) {
    var cr = (lb > 0 ? ob : os) * 0.93;
    g.add(new THREE.Mesh(new THREE.CylinderGeometry(cr, (lb > 0 ? ob : os), 2, 48), bMat)).position.y = totalL - 1;
  }
  if (s.id_big > 0 && lb > 0) {
    var ir = s.id_big / 2;
    var cd = (s.id_big === 30.5) ? 10 : 30;  // #2D浅台阶 vs 深沉孔
    var hm = new THREE.Mesh(new THREE.CylinderGeometry(ir, ir, cd, 32),
      new THREE.MeshBasicMaterial({color: 0xff6644, depthTest: true, depthWrite: true, transparent: true, opacity: 0, clipPlanes: globalClipPlanes, side: THREE.DoubleSide}));
    hm.position.y = totalL - cd / 2;
    hm.userData = {isHole: true};
    g.add(hm);
  }
  if (s.id_small > 0) {
    var ir2 = s.id_small / 2;
    var hm2 = new THREE.Mesh(new THREE.CylinderGeometry(ir2, ir2, totalL + 1, 32),
      new THREE.MeshBasicMaterial({color: 0x44aaff, depthTest: true, depthWrite: true, transparent: true, opacity: 0, clipPlanes: globalClipPlanes, side: THREE.DoubleSide}));
    hm2.position.y = totalL / 2;
    hm2.userData = {isHole: true};
    g.add(hm2);
  }

  g.position.set(0, 0, 0);
  g.visible = (i === DATA.length - 1);
  scene.add(g);
  models.push(g);
}

var ci = DATA.length - 1;
function showSt(idx) {
  for (var i = 0; i < models.length; i++) {
    models[i].visible = (i === idx);
  }
  var btns = document.querySelectorAll("#bar button");
  for (var j = 0; j < btns.length; j++) {
    btns[j].classList.toggle("active", j === idx);
  }
  ci = idx;
  var s = DATA[idx];
  document.getElementById("dimText").textContent =
    s.name + " " + s.desc + " | 粗端φ" + s.od_big + "×" + s.len_big + " 细端φ" + s.od_small + "×" + s.len_small + (s.id_big > 0 ? " 内腔φ" + s.id_big : "") + (s.id_small > 0 ? " 通孔φ" + s.id_small : "");
}

var bar = document.getElementById("bar");
for (var i = 0; i < DATA.length; i++) {
  (function(idx) {
    var b = document.createElement("button");
    b.textContent = DATA[idx].name;
    b.onclick = function() { showSt(idx); };
    if (idx === ci) b.classList.add("active");
    bar.appendChild(b);
  })(i);
}
showSt(ci);

var holesVisible = false;
function toggleHoles() {
  holesVisible = !holesVisible;
  var m = models[ci];
  if (!m) return;
  m.traverse(function(child) {
    if (child.userData && child.userData.isHole) {
      child.material.depthTest = !holesVisible;
      child.material.depthWrite = !holesVisible;
      child.material.opacity = holesVisible ? 0.6 : 0;
      child.material.needsUpdate = true;
    }
  });
  document.getElementById("hint").textContent = holesVisible ?
    "🔍 内腔可见 — 🟠沉孔 🔵通孔 | 按S隐藏 | X剖面" : "🖱旋转/缩放/平移 | 1-7切换工位 | S显示内腔 | X剖面";
}

var clipOn = false;
function toggleSection() {
  clipOn = !clipOn;
  globalClipPlanes.length = 0;
  if (clipOn) {
    globalClipPlanes.push(new THREE.Plane(new THREE.Vector3(1, 0, 0), 0.5));
  }
  document.getElementById("hint").textContent = clipOn ?
    "🔪 剖面模式 — 可旋转查看内部结构 | 按X关闭 | S内腔" : "🖱旋转/缩放/平移 | 1-7切换工位 | S显示内腔 | X剖面";
}

document.addEventListener("keydown", function(e) {
  var k = parseInt(e.key);
  if (k >= 1 && k <= DATA.length) showSt(k - 1);
  if (e.key === "s" || e.key === "S") toggleHoles();
  if (e.key === "x" || e.key === "X") toggleSection();
});

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();
</script>
</body>
</html>"""

html = HTML.replace("__DATA__", DATA_JSON)
path = "D:/cold_heading_die/output/工具手柄_CBP20G.html"
with open(path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"生成: {path} ({len(html)}B)")
print(f"for循环: {'for (var i = 0; i < DATA.length; i++)' in html}")
print(f"S内腔: {'toggleHoles' in html}")
print(f"X剖面: {'toggleSection' in html}")
print(f"clippingPlanes: {'localClippingEnabled' in html}")

os.startfile(path)
print("已打开浏览器")
