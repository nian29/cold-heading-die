"""
从实物照片生成法兰螺母3D v1.0
GLM识别形状 + 标准尺寸估算 → 可旋转3D
"""
import os
import sys
import json
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def generate_flange_nut_3d(S, H, hole, flange_dia, flange_H,
                           product_name="法兰螺母", output_path=None):
    """生成法兰螺母3D查看器"""
    if output_path is None:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
        output_path = os.path.join(out_dir, f"{product_name}_3d.html")

    max_dim = max(S, flange_dia) * 1.5

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{product_name} — 3D视图</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#1a1a2e;overflow:hidden;font-family:"Microsoft YaHei",sans-serif}}
#info{{position:absolute;top:12px;left:16px;color:white;z-index:10;pointer-events:none}}
#info h2{{font-size:1.1em}} #info p{{opacity:0.7;font-size:0.8em;margin-top:4px}}
#toolbar{{position:absolute;top:12px;right:16px;z-index:10;display:flex;gap:6px}}
#toolbar button{{background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.15);color:white;padding:7px 12px;border-radius:4px;cursor:pointer;font-size:0.8em;font-family:inherit;transition:0.2s}}
#toolbar button:hover,#toolbar button.active{{background:rgba(192,57,43,0.6);border-color:#c0392b}}
#hint{{position:absolute;bottom:16px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.3);font-size:0.7em;pointer-events:none}}
</style>
</head>
<body>
<div id="info">
  <h2>🔩 {product_name}</h2>
  <p>S={S}mm | H={H}mm | 孔φ{hole}mm | 法兰φ{flange_dia}×{flange_H}mm</p>
  <p style="opacity:0.5;font-size:0.75em;">⚠ 尺寸为照片估算，实际以测量为准</p>
</div>
<div id="toolbar">
  <button onclick="setView('front')">正视</button>
  <button onclick="setView('top')">俯视</button>
  <button onclick="setView('bottom')">仰视</button>
  <button onclick="toggleWireframe()" id="wireBtn">线框</button>
  <button onclick="toggleExplode()" id="explodeBtn">分解</button>
</div>
<div id="hint">🖱 左键旋转 | 滚轮缩放 | 右键平移 | 可拖拽查看任意角度</div>

<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"></script>

<script>
var S = {S}, H = {H}, hole = {hole}, flangeD = {flange_dia}, flangeH = {flange_H};
var MAX = {max_dim};
var wireframe = false, exploded = false;

// ====== 场景 ======
var scene = new THREE.Scene();
scene.background = new THREE.Color(0x1a1a2e);
scene.fog = new THREE.Fog(0x1a1a2e, MAX*1.5, MAX*4);

var camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 1, 500);
camera.position.set(MAX*1.2, MAX*0.8, MAX*1.5);
camera.lookAt(0, H*0.3, 0);

var renderer = new THREE.WebGLRenderer({{antialias:true}});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;
document.body.appendChild(renderer.domElement);

var controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.minDistance = 3;
controls.maxDistance = MAX*4;
controls.target.set(0, H*0.3, 0);
controls.update();

// ====== 光照 ======
scene.add(new THREE.AmbientLight(0x404060, 1.5));
var key = new THREE.DirectionalLight(0xffffff, 3);
key.position.set(MAX, MAX*1.5, MAX);
key.castShadow = true;
key.shadow.mapSize.set(1024,1024);
scene.add(key);
scene.add(new THREE.DirectionalLight(0x8899cc, 1).translateZ(MAX));
scene.add(new THREE.DirectionalLight(0xcc9977, 0.8).translateX(-MAX));

// ====== 地面参考 ======
var grid = new THREE.PolarGridHelper(MAX*2, 32, 24, 64, 0x333344, 0x222233);
grid.position.y = -H*0.5;
scene.add(grid);

// ====== 构建法兰螺母几何体 ======
var nutGroup = new THREE.Group();
scene.add(nutGroup);

// 材质
var bodyMat = new THREE.MeshStandardMaterial({{color:0x888899, metalness:0.85, roughness:0.25}});
var innerMat = new THREE.MeshStandardMaterial({{color:0x333344, metalness:0.5, roughness:0.5}});
var flangeMat = new THREE.MeshStandardMaterial({{color:0x7788aa, metalness:0.8, roughness:0.3}});
var edgeMat = new THREE.LineBasicMaterial({{color:0xccccdd, transparent:true, opacity:0.25}});

// 六角柱体（上部）
var outerR = S / 1.732;
var hexH = H - flangeH;
var hexGeo = new THREE.CylinderGeometry(outerR, outerR, hexH, 6);
var hexMesh = new THREE.Mesh(hexGeo, bodyMat);
hexMesh.position.y = flangeH + hexH/2;
hexMesh.castShadow = true;
hexMesh.name = 'hex';
nutGroup.add(hexMesh);
nutGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(hexGeo,15), edgeMat)).position.copy(hexMesh.position);

// 法兰（底部圆盘）
var flangeGeo = new THREE.CylinderGeometry(flangeD/2, flangeD/2, flangeH, 48);
var flangeMesh = new THREE.Mesh(flangeGeo, flangeMat);
flangeMesh.position.y = flangeH/2;
flangeMesh.castShadow = true;
flangeMesh.name = 'flange';
nutGroup.add(flangeMesh);
nutGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(flangeGeo,15), edgeMat)).position.copy(flangeMesh.position);

// 中心孔
var holeGeo = new THREE.CylinderGeometry(hole/2, hole/2, H*1.02, 32);
var holeMesh = new THREE.Mesh(holeGeo, innerMat);
holeMesh.position.y = H/2;
holeMesh.name = 'hole';
nutGroup.add(holeMesh);

// 六角顶面倒角（用小一圈的六角柱叠加模拟）
var chamferR = outerR * 0.92;
var chamferH = 1.5;
var chamferGeo = new THREE.CylinderGeometry(chamferR, outerR, chamferH, 6);
var chamferMesh = new THREE.Mesh(chamferGeo, bodyMat);
chamferMesh.position.y = H - chamferH/2;
chamferMesh.name = 'chamfer_top';
nutGroup.add(chamferMesh);
// 底部倒角
var chamferBot = new THREE.Mesh(
  new THREE.CylinderGeometry(outerR, chamferR, chamferH, 6), bodyMat);
chamferBot.position.y = flangeH + chamferH/2;
chamferBot.name = 'chamfer_bot';
nutGroup.add(chamferBot);

// ====== 交互 ======
function setView(v) {{
  var d = MAX*1.6;
  if (v==='front') {{ camera.position.set(0, H*0.5, d); controls.target.set(0, H*0.4, 0); }}
  if (v==='top') {{ camera.position.set(0, d, 0.1); controls.target.set(0, H*0.4, 0); }}
  if (v==='bottom') {{ camera.position.set(0, -d, 0.1); controls.target.set(0, flangeH*0.5, 0); }}
  controls.update();
}}

function toggleWireframe() {{
  wireframe = !wireframe;
  document.getElementById('wireBtn').classList.toggle('active', wireframe);
  nutGroup.children.forEach(function(c) {{
    if (c.material && c.material.isMeshStandardMaterial) c.material.wireframe = wireframe;
  }});
}}

function toggleExplode() {{
  exploded = !exploded;
  document.getElementById('explodeBtn').classList.toggle('active', exploded);
  var offset = exploded ? 20 : 0;
  if (hexMesh) hexMesh.position.y = flangeH + hexH/2 + offset;
  if (holeMesh) holeMesh.position.y = H/2 + offset*0.6;
}}

// 动画
function animate() {{
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}}
animate();
window.addEventListener('resize', function() {{
  camera.aspect = innerWidth/innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
}});
</script>
</body>
</html>'''

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)
    return output_path


if __name__ == "__main__":
    # GLM识别为法兰螺母但无尺寸 → 用M12法兰螺母标准尺寸估算
    # GB/T 6177 法兰螺母 M12: S≈18, H≈12, 法兰≈26, 法兰厚≈4
    S = 18.0
    H = 12.0
    hole = 10.5
    flange_dia = 26.0
    flange_H = 4.0

    # 读取GLM的分析
    print("GLM-4V识别结果: 法兰螺母（实物照片，无标注尺寸）")
    print(f"使用 M12 法兰螺母标准尺寸估算:")
    print(f"  对边 S = {S}mm")
    print(f"  总高 H = {H}mm")
    print(f"  孔径 φ = {hole}mm")
    print(f"  法兰 φ = {flange_dia}mm")
    print(f"  法兰厚 = {flange_H}mm")
    print()

    path = generate_flange_nut_3d(S, H, hole, flange_dia, flange_H,
                                  product_name="法兰螺母-M12估算")
    print(f"3D模型已生成: {path}")

    # 在浏览器打开
    try:
        from browser_open import open_in_browser
        open_in_browser(path)
        print("✅ 已在浏览器打开，可以旋转查看")
    except:
        print(f"手动打开: file:///{path}")
