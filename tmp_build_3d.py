"""重建工具手柄台阶轴3D"""
import json, os, sys
sys.path.insert(0, 'D:/cold_heading_die')

stations = [
    {"name":"线材","od_big":30.2,"od_small":30.2,"len_big":90.98,"len_small":0,"id_big":0,"id_small":0,"color":"#cc8844","desc":"φ30.2×90.98 圆柱"},
    {"name":"#1D切料","od_big":30.2,"od_small":30.2,"len_big":90.98,"len_small":0,"id_big":0,"id_small":0,"color":"#cc8844","desc":"圆柱坯料"},
    {"name":"#2D初镦","od_big":30.4,"od_small":25.55,"len_big":42.54,"len_small":59.04,"id_big":0,"id_small":0,"color":"#dd9955","desc":"头部开始镦粗"},
    {"name":"#3D预成形","od_big":33.9,"od_small":25.59,"len_big":37.09,"len_small":48.09,"id_big":25.59,"id_small":0,"color":"#aaaa99","desc":"头部成形+引导孔"},
    {"name":"#4D成形","od_big":34.08,"od_small":25.62,"len_big":40.99,"len_small":46.98,"id_big":25.62,"id_small":0,"color":"#9999aa","desc":"精整外形"},
    {"name":"#5D冲沉孔","od_big":34.23,"od_small":25.66,"len_big":40.83,"len_small":61.41,"id_big":24.08,"id_small":0,"color":"#8899aa","desc":"沉孔φ24×深30"},
    {"name":"#6D成品","od_big":34.30,"od_small":25.70,"len_big":40.5,"len_small":77.0,"id_big":24.00,"id_small":16.0,"color":"#778899","desc":"成品·通孔φ16贯穿"},
]

sj = json.dumps(stations, ensure_ascii=False)

html = r'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>工具手柄台阶轴6工位-CBP-206I</title>
<style>*{margin:0;padding:0}body{background:#1a1a2e;overflow:hidden;font-family:"Microsoft YaHei",sans-serif;user-select:none}
#info{position:absolute;top:10px;left:14px;color:white;z-index:10;pointer-events:none}#info h2{font-size:1em}#info .dim{opacity:0.7;font-size:0.8em}
#bar{position:absolute;top:10px;right:14px;z-index:10;display:flex;gap:3px;flex-wrap:wrap;max-width:400px;justify-content:flex-end}
#bar button{background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.12);color:white;padding:4px 8px;border-radius:3px;cursor:pointer;font-size:0.7em;font-family:inherit}
#bar button:hover,#bar button.active{background:rgba(192,57,43,0.6);border-color:#c0392b}
#hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.25);font-size:0.65em;pointer-events:none}</style></head><body>
<div id="info"><h2>🔧 工具手柄 台阶轴 6工位冷镦变形</h2><div class="dim" id="dimText">20CrMo|CBP-206I|粗端φ34.3 细端φ25.7 全长~130</div></div>
<div id="bar"></div><div id="hint">🖱旋转/缩放/平移|1-7切换工位|A自动播放</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"></script>
<script>var ST='''+sj+r''';
var scene=new THREE.Scene();scene.background=new THREE.Color(0x1a1a2e);scene.fog=new THREE.Fog(0x1a1a2e,350,600);
var camera=new THREE.PerspectiveCamera(45,innerWidth/innerHeight,1,800);camera.position.set(120,60,180);camera.lookAt(0,50,0);
var renderer=new THREE.WebGLRenderer({antialias:true});renderer.setSize(innerWidth,innerHeight);renderer.setPixelRatio(Math.min(devicePixelRatio,2));
renderer.shadowMap.enabled=true;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.2;document.body.appendChild(renderer.domElement);
var controls=new THREE.OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.dampingFactor=0.08;controls.minDistance=20;controls.maxDistance=500;controls.target.set(0,50,0);controls.update();
scene.add(new THREE.AmbientLight(0x404060,1.5));var key=new THREE.DirectionalLight(0xffffff,3);key.position.set(150,200,150);key.castShadow=true;key.shadow.mapSize.set(1024,1024);scene.add(key);scene.add(new THREE.DirectionalLight(0x8899cc,1).translateZ(150));scene.add(new THREE.DirectionalLight(0xcc9977,0.8).translateX(-150));

function makePart(s,isFirst){
  var g=new THREE.Group();var c=new THREE.Color(s.color||"#888899");
  var ob=s.od_big/2,os=s.od_small/2,lb=s.len_big||40,ls=s.len_small||77,totalL=lb+ls;
  // 细端
  if(ls>0&&os>0){
    var sg=new THREE.CylinderGeometry(os,os,ls,isFirst?48:6);
    var sm=new THREE.Mesh(sg,new THREE.MeshStandardMaterial({color:c,metalness:0.85,roughness:0.25}));
    sm.position.y=ls/2;sm.castShadow=true;g.add(sm);
    g.add(new THREE.LineSegments(new THREE.EdgesGeometry(sg,15),new THREE.LineBasicMaterial({color:0xccccdd,opacity:0.3,transparent:true}))).position.copy(sm.position);
  }
  // 粗端
  if(lb>0&&ob>0){
    var bg=new THREE.CylinderGeometry(ob,ob,lb,6);
    var bm=new THREE.Mesh(bg,new THREE.MeshStandardMaterial({color:c,metalness:0.85,roughness:0.25}));
    bm.position.y=ls+lb/2;bm.castShadow=true;g.add(bm);
    g.add(new THREE.LineSegments(new THREE.EdgesGeometry(bg,15),new THREE.LineBasicMaterial({color:0xccccdd,opacity:0.3,transparent:true}))).position.copy(bm.position);
  }
  // 台阶环
  if(ls>0&&lb>0&&ob>os){
    var rg=new THREE.RingGeometry(os,ob,48);var rm=new THREE.Mesh(rg,new THREE.MeshStandardMaterial({color:c,metalness:0.8,roughness:0.3,side:THREE.DoubleSide}));
    rm.rotation.x=-Math.PI/2;rm.position.y=ls;g.add(rm);
  }
  // 粗端倒角
  if(lb>0&&ob>0){
    var cr=ob*0.93;var cg=new THREE.CylinderGeometry(cr,ob,2,48);
    var cm=new THREE.Mesh(cg,new THREE.MeshStandardMaterial({color:c,metalness:0.85,roughness:0.25}));cm.position.y=totalL-1;g.add(cm);
  }
  // 沉孔
  if(s.id_big>0&&lb>0){
    var ir=s.id_big/2;var cd=Math.min(30,lb);
    var ig=new THREE.CylinderGeometry(ir,ir,cd*1.02,32);
    var im=new THREE.Mesh(ig,new THREE.MeshStandardMaterial({color:0x222233,metalness:0.5,roughness:0.5}));im.position.y=totalL-cd/2;g.add(im);
  }
  // 通孔
  if(s.id_small>0){
    var ir2=s.id_small/2;var ig2=new THREE.CylinderGeometry(ir2,ir2,totalL*1.02,32);
    var im2=new THREE.Mesh(ig2,new THREE.MeshStandardMaterial({color:0x111122,metalness:0.5,roughness:0.5}));im2.position.y=totalL/2;g.add(im2);
  }
  return g;
}

var models=[],sp=80,tw=(ST.length-1)*sp,sx=-tw/2;
ST.forEach(function(s,i){var g=makePart(s,i===0||i===1);g.position.x=sx+i*sp;g.visible=false;scene.add(g);models.push(g)});
var ci=ST.length-1;models[ci].visible=true;
function upInfo(idx){var s=ST[idx];document.getElementById("dimText").textContent=s.name+" "+s.desc+" | 粗φ"+s.od_big+"×"+s.len_big+" 细φ"+s.od_small+"×"+s.len_small+(s.id_big>0?" 沉孔φ"+s.id_big:"")+(s.id_small>0?" 通孔φ"+s.id_small:"");}upInfo(ci);
var bar=document.getElementById("bar");ST.forEach(function(s,i){var b=document.createElement("button");b.textContent=s.name;b.onclick=function(){showSt(i)};if(i===ci)b.classList.add("active");bar.appendChild(b)});
function showSt(idx){models.forEach(function(m,i){m.visible=(i===idx)});document.querySelectorAll("#bar button").forEach(function(b,i){b.classList.toggle("active",i===idx)});ci=idx;upInfo(idx)}
document.addEventListener("keydown",function(e){var k=parseInt(e.key);if(k>=1&&k<=ST.length)showSt(k-1);if(e.key==="a"||e.key==="A"){var n=(ci+1)%ST.length;showSt(n)}});
function animate(){requestAnimationFrame(animate);controls.update();renderer.render(scene,camera)}animate();
window.addEventListener("resize",function(){camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight)});
</script></body></html>'''

path = 'D:/cold_heading_die/output/工具手柄_台阶轴_3d.html'
with open(path,'w',encoding='utf-8') as f: f.write(html)
print(f'3D: {path}')

from browser_open import open_in_browser
open_in_browser(path)
print('OK')
