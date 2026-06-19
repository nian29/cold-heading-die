"""
独立 3D 查看器 v5.0 — 基于已验证的 Mini Test 模式
=====================================================
核心原则：只加功能，不改基础管线。
Mini Test 证明可行的部分，一行不动。
"""

import os, json, glob, base64

MODEL_DIR = r"D:\cold_heading_die\output\3d_models"
OUT_PATH = r"D:\cold_heading_die\output\冷镦3D查看器.html"
SUMMARY_FILE = r"D:\cold_heading_die\output\3d_models\M20_3d_summary.json"


def build():
    # ==== 收集模型 ====
    stl_files = sorted(glob.glob(os.path.join(MODEL_DIR, "*.stl")))
    seen = {}
    for f in stl_files:
        basename = os.path.basename(f).replace('.stl', '')
        parts = basename.split('_')
        name = parts[-1] if len(parts) > 1 else basename
        if name in ('v2', 'Final') or name.startswith('_'):
            continue
        mtime = os.path.getmtime(f)
        if name not in seen or mtime > seen[name][1]:
            seen[name] = (f, mtime)

    def sk(item):
        try: return int(item[0].replace('D', ''))
        except: return 99
    sorted_models = sorted(seen.items(), key=sk)

    models = []
    for name, (fp, _) in sorted_models:
        with open(fp, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('ascii')
        models.append({"name": name, "data": b64})

    dims = {}
    if os.path.exists(SUMMARY_FILE):
        with open(SUMMARY_FILE, 'r', encoding='utf-8') as f:
            for d in json.load(f):
                dims[d["name"]] = d

    # ==== 用 json.dumps 生成安全 JS ====
    models_js = json.dumps(models, ensure_ascii=False)
    dims_js = json.dumps(dims, ensure_ascii=False)

    # ==== 构建 HTML ====
    html = '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n'
    html += '<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">\n'
    html += '<title>3D Viewer</title>\n<style>\n'
    html += '*{margin:0;padding:0;box-sizing:border-box}\n'
    html += 'body{background:#1a1a2e;font-family:"Microsoft YaHei",sans-serif;overflow:hidden;height:100vh}\n'
    html += '#c{position:fixed;top:0;left:0;width:100%;height:100%}\n'
    html += '#topbar{position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:20;display:flex;gap:6px;flex-wrap:wrap;max-width:95vw}\n'
    html += '.sb{padding:9px 14px;border:2px solid rgba(255,255,255,0.2);background:rgba(0,0,0,0.7);color:#bbb;border-radius:8px;cursor:pointer;font-size:13px}\n'
    html += '.sb:hover{border-color:#e74c3c;color:#fff}\n'
    html += '.sb.on{background:#c0392b;border-color:#c0392b;color:#fff}\n'
    html += '#bbar{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);z-index:20;display:flex;gap:8px}\n'
    html += '.cb{padding:7px 12px;border:1px solid rgba(255,255,255,0.15);background:rgba(0,0,0,0.55);color:#999;border-radius:6px;cursor:pointer;font-size:12px}\n'
    html += '.cb:hover{border-color:#fff;color:#fff}\n'
    html += '.cb.on{background:#2980b9;border-color:#2980b9;color:#fff}\n'
    html += '#info{position:fixed;top:90px;left:16px;z-index:15;background:rgba(0,0,0,0.75);color:#ddd;padding:12px 16px;border-radius:8px;font-size:13px;line-height:1.6;pointer-events:none}\n'
    html += '.sn{color:#e74c3c;font-size:16px;font-weight:bold}\n'
    html += '.lb{color:#888;font-size:11px}\n'
    html += '.vl{color:#fff;font-weight:bold}\n'
    html += '#help{position:fixed;bottom:80px;right:16px;z-index:15;color:#555;font-size:11px;text-align:right;pointer-events:none}\n'
    html += '#pwrap{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);z-index:30;text-align:center;width:260px}\n'
    html += '#pbar{width:100%;height:6px;background:rgba(255,255,255,0.1);border-radius:3px;overflow:hidden;margin:10px 0}\n'
    html += '#pfill{height:100%;width:0%;background:linear-gradient(90deg,#c0392b,#e74c3c);border-radius:3px;animation:bar 3s ease-out forwards}\n'
    html += '@keyframes bar{0%{width:0%}40%{width:55%}70%{width:82%}100%{width:93%}}\n'
    html += '#ptxt{color:#ccc;font-size:14px}\n'
    html += '#ppct{color:#888;font-size:12px}\n'
    html += '</style>\n</head>\n<body>\n'
    html += '<div id="c"></div>\n'
    html += '<div id="topbar"></div>\n'
    html += '<div id="bbar">\n'
    html += '<button class="cb" id="bw" onclick="toggleWire()">线框</button>\n'
    html += '<button class="cb" id="bs" onclick="toggleSection()">剖面</button>\n'
    html += '<button class="cb" onclick="resetView()">复位</button>\n'
    html += '<button class="cb" onclick="viewTop()">俯视</button>\n'
    html += '<button class="cb" onclick="viewFront()">正视</button>\n'
    html += '</div>\n'
    html += '<div id="info"><div class="sn" id="iname">--</div>'
    html += '<div><span class="lb">S: </span><span class="vl" id="is">--</span></div>'
    html += '<div><span class="lb">H: </span><span class="vl" id="ih">--</span></div>'
    html += '<div><span class="lb">D: </span><span class="vl" id="ihole">--</span></div></div>\n'
    html += '<div id="help">Left=rotate Scroll=zoom Right=pan<br>1-6 station W=wire S=section R=reset</div>\n'
    html += '<div id="pwrap"><div id="ptxt">Loading...</div><div id="pbar"><div id="pfill"></div></div><div id="ppct"></div></div>\n'

    # ==== Script section: EXACT same pattern as working Mini Test ====
    html += '\n<!-- Scripts: same as proven Mini Test -->\n'
    html += '<script src="lib/three.min.js"></script>\n'
    html += '<script src="lib/STLLoader.js"></script>\n'
    html += '<script src="lib/OrbitControls.js"></script>\n'
    html += '<script src="lib/BufferGeometryUtils.js"></script>\n'

    html += '\n<script>\n'
    html += '// Model data: json.dumps() generated = proven safe\n'
    html += 'var MODEL_DATA = ' + models_js + ';\n'
    html += 'var DIMS = ' + dims_js + ';\n'
    html += 'var MODELS = MODEL_DATA;\n'
    html += 'MODEL_DATA = null;\n'
    html += '\n'
    html += 'function getBuffer(idx) {\n'
    html += '  var m = MODELS[idx];\n'
    html += '  if (m._buf) return m._buf;\n'
    html += '  var bin = atob(m.data);\n'
    html += '  var bytes = new Uint8Array(bin.length);\n'
    html += '  for (var i=0; i<bin.length; i++) bytes[i] = bin.charCodeAt(i);\n'
    html += '  m._buf = bytes.buffer;\n'
    html += '  m.data = null;\n'
    html += '  return m._buf;\n'
    html += '}\n'

    # ==== App init: built on proven Mini Test pattern ====
    html += '''
// ==== Init: proven Mini Test pattern + OrbitControls + UI ====
var pwrap = document.getElementById('pwrap');
var ptxt = document.getElementById('ptxt');
var pfill = document.getElementById('pfill');
var ppct = document.getElementById('ppct');

ptxt.textContent = 'Init scene...';
pfill.style.width = '95%';
ppct.textContent = '95%';

var container = document.getElementById('c');
var W = container.clientWidth, H = container.clientHeight;

// Scene (same as Mini Test)
var scene = new THREE.Scene();
scene.background = new THREE.Color(0x2a2a30);  // dark slate — shows metal contrast
// Five-point lighting
var keyLight = new THREE.DirectionalLight(0xffffff, 3.0);
keyLight.position.set(8, 6, 5); scene.add(keyLight);
var topLight = new THREE.DirectionalLight(0xeeeeff, 2.5);
topLight.position.set(0, 15, 1); scene.add(topLight);
var rimL = new THREE.DirectionalLight(0x8899cc, 2.0);
rimL.position.set(-5, 3, -6); scene.add(rimL);
var rimR = new THREE.DirectionalLight(0x99aacc, 1.8);
rimR.position.set(6, 2, -5); scene.add(rimR);
var fillLight = new THREE.DirectionalLight(0xcc9977, 1.0);
fillLight.position.set(3, -1, -2); scene.add(fillLight);
scene.add(new THREE.AmbientLight(0x111122, 0.15));

// Camera
var camera = new THREE.PerspectiveCamera(45, W/H, 0.5, 500);
camera.position.set(30, 20, 35);

// Renderer (same as Mini Test)
var renderer = new THREE.WebGLRenderer({antialias:true,alpha:false});
renderer.setSize(W, H);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.localClippingEnabled = true;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.2;
container.appendChild(renderer.domElement);

// OrbitControls
var controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.target.set(0, 0, 0);
controls.minDistance = 5;
controls.maxDistance = 100;
controls.update();

// Grid
var grid = new THREE.GridHelper(60, 20, 0x333355, 0x222244);
grid.position.y = -15;
scene.add(grid);

// Model group
var modelGroup = new THREE.Group();
scene.add(modelGroup);

// STL loader (same as Mini Test)
var stlLoader = new THREE.STLLoader();

// Clip plane
var clipPlane = new THREE.Plane(new THREE.Vector3(1,0,0), 0);
var clipEnabled = false;
var wireEnabled = false;
var currentMesh = null;
var wireframeMesh = null;
var currentIdx = -1;

// ==== Load model (proven parse pattern from Mini Test) ====
function loadModel(idx) {
  if (idx === currentIdx) return;
  currentIdx = idx;

  // Cleanup
  while(modelGroup.children.length > 0) {
    var c = modelGroup.children[0];
    modelGroup.remove(c);
    if (c.geometry) c.geometry.dispose();
    if (c.material) c.material.dispose();
  }

  ptxt.textContent = 'Loading ' + MODELS[idx].name + '...';
  pfill.style.width = '97%';
  ppct.textContent = '97%';

  setTimeout(function() {
    try {
      // Parse STL - EXACT same pattern as Mini Test step 7
      var buf = getBuffer(idx);
      var geo = stlLoader.parse(buf);

      // Center + scale
      geo.computeBoundingBox();
      var bb = geo.boundingBox;
      var cx = (bb.max.x + bb.min.x) / 2;
      var cy = (bb.max.y + bb.min.y) / 2;
      var cz = (bb.max.z + bb.min.z) / 2;
      geo.translate(-cx, -cy, -cz);
      var size = Math.max(bb.max.x-bb.min.x, bb.max.y-bb.min.y, bb.max.z-bb.min.z);
      var s = 20 / size;
      geo.scale(s, s, s);

      // Material + Mesh - same as Mini Test step 8
      // Smooth normals (STL = triangle soup, need merge first)
      geo = THREE.BufferGeometryUtils.mergeVertices(geo);
      geo.computeVertexNormals();

      var mat = new THREE.MeshStandardMaterial({
        color: 0x888888,       // grey base — metal color comes from specular
        metalness: 0.95,        // near-pure metal
        roughness: 0.22,        // polished steel finish
        flatShading: false,
        side: THREE.DoubleSide,
        clippingPlanes: clipEnabled ? [clipPlane] : [],
        clipShadows: true
      });
      currentMesh = new THREE.Mesh(geo, mat);
      modelGroup.add(currentMesh);

      // Wireframe
      var wmat = new THREE.MeshBasicMaterial({
        color: 0xffaa44, wireframe: true,
        clippingPlanes: clipEnabled ? [clipPlane] : []
      });
      wireframeMesh = new THREE.Mesh(geo, wmat);
      wireframeMesh.visible = wireEnabled;
      modelGroup.add(wireframeMesh);

      // Update UI
      var btns = document.querySelectorAll('.sb');
      for (var i = 0; i < btns.length; i++) {
        btns[i].classList.toggle('on', i === idx);
      }
      updateInfo(MODELS[idx].name);

      // Hide progress
      pwrap.style.display = 'none';

    } catch(e) {
      ptxt.textContent = 'Error: ' + e.message;
      ppct.textContent = 'FAIL';
      console.error(e);
    }
  }, 50);
}

// ==== Build station buttons ====
var topbar = document.getElementById('topbar');
MODELS.forEach(function(m, i) {
  var btn = document.createElement('button');
  btn.className = 'sb';
  btn.textContent = m.name;
  btn.addEventListener('click', function() { loadModel(i); });
  topbar.appendChild(btn);
});

// ==== Load first model ====
if (MODELS.length > 0) loadModel(0);

// ==== Info panel ====
function updateInfo(name) {
  document.getElementById('iname').textContent = name;
  var d = DIMS[name];
  document.getElementById('is').textContent = (d && d.S) ? d.S.toFixed(2) + ' mm' : '--';
  document.getElementById('ih').textContent = (d && d.H) ? d.H.toFixed(2) + ' mm' : '--';
  document.getElementById('ihole').textContent = (d && d.hole) ? 'phi' + d.hole.toFixed(2) + ' mm' : '--';
}

// ==== Clip/Wire toggles ====
function applyClip() {
  [currentMesh, wireframeMesh].forEach(function(m) {
    if (!m || !m.material) return;
    m.material.clippingPlanes = clipEnabled ? [clipPlane] : [];
    m.material.needsUpdate = true;
  });
}

function toggleSection() {
  clipEnabled = !clipEnabled;
  document.getElementById('bs').classList.toggle('on', clipEnabled);
  clipPlane.constant = 0;
  clipPlane.normal.set(1, 0, 0);
  applyClip();
}

function toggleWire() {
  wireEnabled = !wireEnabled;
  document.getElementById('bw').classList.toggle('on', wireEnabled);
  if (wireframeMesh) wireframeMesh.visible = wireEnabled;
}

function resetView() { camera.position.set(30, 20, 35); controls.target.set(0, 0, 0); controls.update(); }
function viewTop() { var t = controls.target; camera.position.set(t.x, t.y + 40, t.z + 0.1); controls.update(); }
function viewFront() { var t = controls.target; camera.position.set(t.x, t.y, t.z + 40); controls.update(); }

// ==== Events ====
window.addEventListener('resize', function() {
  camera.aspect = container.clientWidth / container.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(container.clientWidth, container.clientHeight);
});

document.addEventListener('keydown', function(e) {
  switch(e.key.toLowerCase()) {
    case 'w': toggleWire(); break;
    case 's': toggleSection(); break;
    case 'r': resetView(); break;
    case 't': viewTop(); break;
    case 'f': viewFront(); break;
    case '1':case '2':case '3':case '4':case '5':case '6':
      var idx = parseInt(e.key) - 1;
      if (idx < MODELS.length) loadModel(idx);
      break;
  }
});

// ==== Render loop ====
function animate() {
  requestAnimationFrame(animate);
  controls.update();
  if (clipEnabled) {
    var t = Date.now() * 0.0003;
    clipPlane.normal.set(Math.cos(t), 0, Math.sin(t)).normalize();
    applyClip();
  }
  renderer.render(scene, camera);
}
animate();
</script>
</body>
</html>'''

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        f.write(html)

    kb = round(os.path.getsize(OUT_PATH) / 1024, 1)
    print("Viewer: {} models, {} KB".format(len(models), kb))

    from browser_open import open_in_browser
    open_in_browser(OUT_PATH)


if __name__ == "__main__":
    build()
