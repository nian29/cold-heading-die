"""工具手柄 COP-206L 7工位精确3D — 基于glm-4v多次交叉验证数据"""
import json, os, sys; sys.path.insert(0,'D:/cold_heading_die')

# 经验证数据: φ34.3×φ24×130L, 20CrMo, COP-206L, 台阶轴
stations = [
    {"name":"线材","od_big":30.2,"od_small":30.2,"len_big":90.98,"len_small":0,"id_big":0,"id_small":0,"color":"#cc8844","desc":"φ30.2×90.98"},
    {"name":"#1D切料","od_big":30.2,"od_small":30.2,"len_big":90.98,"len_small":0,"id_big":0,"id_small":0,"color":"#cc8844","desc":"切料圆柱"},
    {"name":"#2D初镦","od_big":30.4,"od_small":25.55,"len_big":42.54,"len_small":59.04,"id_big":0,"id_small":0,"color":"#dd9955","desc":"细端缩径+头部镦粗"},
    {"name":"#3D预成形","od_big":33.9,"od_small":25.59,"len_big":37.09,"len_small":48.09,"id_big":25.59,"id_small":0,"color":"#bbaa88","desc":"头部成形+引导孔"},
    {"name":"#4D成形","od_big":34.08,"od_small":25.62,"len_big":40.99,"len_small":46.98,"id_big":25.62,"id_small":0,"color":"#aaaacc","desc":"精整外形"},
    {"name":"#5D冲沉孔","od_big":34.23,"od_small":25.66,"len_big":40.83,"len_small":61.41,"id_big":24.08,"id_small":0,"color":"#8899bb","desc":"沉孔φ24×深30"},
    {"name":"#6D预通孔","od_big":34.27,"od_small":25.68,"len_big":40.5,"len_small":77.0,"id_big":24.0,"id_small":0,"color":"#7788aa","desc":"扩孔/预通"},
    {"name":"#7D成品","od_big":34.30,"od_small":25.70,"len_big":40.5,"len_small":77.0,"id_big":24.0,"id_small":16.0,"color":"#667799","desc":"通孔φ16贯穿✅"},
]

sj = json.dumps(stations, ensure_ascii=False)

html = r'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>工具手柄7工位 COP-206L</title>
<style>*{margin:0;padding:0}body{background:#1a1a2e;overflow:hidden;font-family:"Microsoft YaHei",sans-serif;user-select:none}
#info{position:absolute;top:10px;left:14px;color:white;z-index:10;pointer-events:none}#info h2{font-size:1em}#info .dim{opacity:0.7;font-size:0.8em}
#bar{position:absolute;top:10px;right:10px;z-index:10;display:flex;gap:2px;flex-wrap:wrap;max-width:420px;justify-content:flex-end}
#bar button{background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.12);color:white;padding:3px 6px;border-radius:3px;cursor:pointer;font-size:0.65em;font-family:inherit}
#bar button:hover,#bar button.active{background:rgba(192,57,43,0.6);border-color:#c0392b}
#legend{position:absolute;bottom:50px;left:14px;color:rgba(255,255,255,0.4);font-size:0.65em;z-index:10}
#hint{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,0.25);font-size:0.65em;pointer-events:none}</style></head><body>
<div id="info"><h2>🔧 工具手柄 · 7工位台阶轴冷镦变形</h2><div class="dim" id="dimText">20CrMo|COP-206L|粗端φ34.3 细端φ25.7 全长130 沉孔φ24深30 通孔φ16</div></div>
<div id="bar"></div><div id="legend">🟡线材 🟠切料 🟤初镦 ⬜预成形 🔵成形 🔷冲沉孔 🔶预通 🟦成品</div>
<div id="hint">🖱旋转/缩放/平移|1-8切换工位|A自动播放|空格暂停</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.145.0/examples/js/controls/OrbitControls.js"></script>
<script>var ST='''+sj+r''';
var scene=new THREE.Scene();scene.background=new THREE.Color(0x1a1a2e);scene.fog=new THREE.Fog(0x1a1a2e,350,600);
var camera=new THREE.PerspectiveCamera(45,innerWidth/innerHeight,1,800);
var defaultTX=sx+(ST.length-1)*sp; // 最后一个工位X坐标
camera.position.set(defaultTX+120,70,180);camera.lookAt(defaultTX,50,0);
var renderer=new THREE.WebGLRenderer({antialias:true});renderer.setSize(innerWidth,innerHeight);renderer.setPixelRatio(Math.min(devicePixelRatio,2));
renderer.shadowMap.enabled=true;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.2;document.body.appendChild(renderer.domElement);
var controls=new THREE.OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.dampingFactor=0.08;controls.minDistance=30;controls.maxDistance=500;controls.target.set(defaultTX,50,0);controls.update();
scene.add(new THREE.AmbientLight(0x404060,1.5));var key=new THREE.DirectionalLight(0xffffff,3);key.position.set(200,250,200);key.castShadow=true;key.shadow.mapSize.set(1024,1024);scene.add(key);scene.add(new THREE.DirectionalLight(0x8899cc,1).translateZ(200));scene.add(new THREE.DirectionalLight(0xcc9977,0.8).translateX(-200));
var grid=new THREE.PolarGridHelper(300,48,32,64,0x333344,0x222233);grid.position.y=-5;scene.add(grid);

// 台阶轴生成器
function makeSteppedShaft(s,isFirst){
  var g=new THREE.Group();var c=new THREE.Color(s.color||"#888899");
  var ob=s.od_big/2,os=s.od_small/2,lb=s.len_big||40,ls=s.len_small||77,totalL=lb+ls;
  var segs=isFirst?48:6;
  var bMat=new THREE.MeshStandardMaterial({color:c,metalness:0.85,roughness:0.22});
  var hMat=new THREE.MeshStandardMaterial({color:0x1a1a2e,metalness:0.5,roughness:0.5});

  // 细端圆柱(下半段)
  if(ls>0&&os>0){
    var sg=new THREE.CylinderGeometry(os,os,ls,segs);var sm=new THREE.Mesh(sg,bMat);
    sm.position.y=ls/2;sm.castShadow=true;g.add(sm);
    var el=new THREE.LineSegments(new THREE.EdgesGeometry(sg,15),new THREE.LineBasicMaterial({color:0xccccdd,transparent:true,opacity:0.25}));
    el.position.y=ls/2;g.add(el);
  }
  // 台阶过渡锥面(90°台阶→平滑过渡)
  if(ls>0&&lb>0&&Math.abs(ob-os)>0.5){
    var taperH=1.5;var taperGeo=new THREE.CylinderGeometry(os,ob,taperH,48);
    var taperMesh=new THREE.Mesh(taperGeo,bMat);taperMesh.position.y=ls+taperH/2;g.add(taperMesh);
  }
  // 粗端圆柱(上半段)
  if(lb>0&&ob>0){
    var bg=new THREE.CylinderGeometry(ob,ob,lb-(ls>0?1.5:0),segs);
    var bm=new THREE.Mesh(bg,bMat);bm.position.y=ls+1.5+(lb-1.5)/2;bm.castShadow=true;g.add(bm);
    el=new THREE.LineSegments(new THREE.EdgesGeometry(bg,15),new THREE.LineBasicMaterial({color:0xccccdd,transparent:true,opacity:0.25}));
    el.position.y=ls+1.5+(lb-1.5)/2;g.add(el);
  }
  // 粗端顶部倒角
  if(lb>0&&ob>0){var cr=ob*0.93;var cg=new THREE.CylinderGeometry(cr,ob,2,48);var cm=new THREE.Mesh(cg,bMat);cm.position.y=totalL-1;g.add(cm);}
  // 细端底部倒角
  if(ls>0&&os>0){var bcr=os*0.93;var bcg=new THREE.CylinderGeometry(os,bcr,1.5,48);var bcm=new THREE.Mesh(bcg,bMat);bcm.position.y=0.75;g.add(bcm);}

  // 沉孔(粗端顶部φ24×深30)
  if(s.id_big>0){
    var cd=30;var ir=s.id_big/2;
    var ig=new THREE.CylinderGeometry(ir,ir,cd*1.02,32);
    var im=new THREE.Mesh(ig,hMat);im.position.y=totalL-cd/2;g.add(im);
    // 沉孔底过渡
    var bg2=new THREE.CylinderGeometry(ir*0.95,ir,0.8,32);
    var bm2=new THREE.Mesh(bg2,hMat);bm2.position.y=totalL-cd-0.4;g.add(bm2);
  }
  // 通孔(贯穿全长)
  if(s.id_small>0){
    var ir2=s.id_small/2;
    var ig2=new THREE.CylinderGeometry(ir2,ir2,totalL*1.02,32);
    var im2=new THREE.Mesh(ig2,new THREE.MeshStandardMaterial({color:0x0a0a1a,metalness:0.4,roughness:0.6}));
    im2.position.y=totalL/2;g.add(im2);
  }
  // 台阶环标记
  if(ls>0&&lb>0&&ob>os){
    var rg=new THREE.RingGeometry(os,ob,64);var rm=new THREE.Mesh(rg,new THREE.MeshStandardMaterial({color:0xffffff,metalness:0.5,roughness:0.5,side:THREE.DoubleSide,transparent:true,opacity:0.15}));
    rm.rotation.x=-Math.PI/2;rm.position.y=ls;g.add(rm);
  }
  return g;
}

var models=[],sp=85,tw=(ST.length-1)*sp,sx=-tw/2;
ST.forEach(function(s,i){var g=makeSteppedShaft(s,i===0||i===1);g.position.x=sx+i*sp;g.visible=false;scene.add(g);models.push(g)});

var ci=ST.length-1,autoPlay=null;models[ci].visible=true;
function upInfo(idx){var s=ST[idx];document.getElementById("dimText").textContent=s.name+" "+s.desc+"|粗φ"+s.od_big+"×"+s.len_big+"mm 细φ"+s.od_small+"×"+s.len_small+"mm"+(s.id_big>0?" 沉孔φ"+s.id_big:"")+(s.id_small>0?" 通孔φ"+s.id_small:"");}upInfo(ci);
var bar=document.getElementById("bar");ST.forEach(function(s,i){var b=document.createElement("button");b.textContent=s.name;b.onclick=function(){showSt(i)};if(i===ci)b.classList.add("active");bar.appendChild(b)});
function showSt(idx){models.forEach(function(m,i){m.visible=(i===idx)});document.querySelectorAll("#bar button").forEach(function(b,i){b.classList.toggle("active",i===idx)});ci=idx;upInfo(idx);
// 相机平滑移动到当前工位
var tx=sx+idx*sp,ty=50,tz=200;
var start={x:controls.target.x,y:controls.target.y,z:controls.target.z};
var end={x:tx,y:ty,z:0};
var startTime=Date.now(),duration=600;
function animCam(){var p=Math.min((Date.now()-startTime)/duration,1);var e=1-Math.pow(1-p,3);
controls.target.set(start.x+(end.x-start.x)*e,start.y+(end.y-start.y)*e,start.z+(end.z-start.z)*e);
if(p<1)requestAnimationFrame(animCam)}
animCam();}
document.addEventListener("keydown",function(e){var k=parseInt(e.key);if(k>=1&&k<=ST.length)showSt(k-1);if(e.key==="a"||e.key==="A"||e.key===" "){e.preventDefault();if(e.key===" "){if(autoPlay){clearInterval(autoPlay);autoPlay=null}else{autoPlay=setInterval(function(){showSt((ci+1)%ST.length)},1500)}}else{var n=(ci+1)%ST.length;showSt(n)}}});
function animate(){requestAnimationFrame(animate);controls.update();renderer.render(scene,camera)}animate();
window.addEventListener("resize",function(){camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight)});
</script></body></html>'''

path = 'D:/cold_heading_die/output/工具手柄_COP206L_7工位_精确3d.html'
with open(path,'w',encoding='utf-8') as f: f.write(html)
print(f'3D: {path}')
from browser_open import open_in_browser
open_in_browser(path)
print('OK')
