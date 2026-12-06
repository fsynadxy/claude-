// 星见坂学园 · 网页版
// 校园几何来自 Godot 导出的 campus.glb（含 Blender 精细教学楼），材质按名字在这里用着色器重建。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

{
const $ = (id) => document.getElementById(id);
const lbar = $('lbar'), lmsg = $('lmsg');
const fail = (e) => { $('err').textContent = '加载失败：' + (e && e.message ? e.message : e); console.error(e); };

// ------------------------------------------------------------ 渲染器
const canvas = $('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.AgXToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(36, innerWidth / innerHeight, 0.08, 4000);
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.55, 0.55, 0.9);
composer.addPass(bloom);
composer.addPass(new OutputPass());
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight); composer.setSize(innerWidth, innerHeight);
});
const U = { uTime: { value: 0 } };   // 所有自定义着色器共享的时间

// ------------------------------------------------------------ 着色器片段
const NOISE = `
float hash12(vec2 p){vec3 p3=fract(vec3(p.xyx)*.1031);p3+=dot(p3,p3.yzx+33.33);return fract((p3.x+p3.y)*p3.z);}
float vnoise(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.-2.*f);
 return mix(mix(hash12(i),hash12(i+vec2(1,0)),u.x),mix(hash12(i+vec2(0,1)),hash12(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*vnoise(p);p=p*2.03+vec2(17.1,9.2);a*=.5;}return s;}
vec2 triuv(vec3 wp,vec3 wn){vec3 a=abs(wn);if(a.y>a.x&&a.y>a.z)return wp.xz;if(a.x>a.z)return vec2(wp.z,wp.y);return wp.xy;}`;

// 给标准材质注入：世界坐标 vW / 世界法线 vWN，以及在漫反射颜色确定后执行的自定义代码
function patch(mat, { frag = '', vert = '', decl = '', uniforms = {}, replaceColor = false }) {
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U, uniforms);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uTime;\nvarying vec3 vW;\nvarying vec3 vWN;\nvarying vec2 vUv2;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=(modelMatrix*vec4(transformed,1.)).xyz;vWN=normalize(mat3(modelMatrix)*objectNormal);\n' + vert);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uTime;\nvarying vec3 vW;\nvarying vec3 vWN;\nvarying vec2 vUv2;\n' + NOISE + decl)
      .replace('#include <color_fragment>', replaceColor ? frag : '#include <color_fragment>\n' + frag);
  };
  mat.customProgramCacheKey = () => mat.name + '_p';
  return mat;
}

const col = (h) => new THREE.Color(h);
const v3 = (c) => new THREE.Vector3(c.r, c.g, c.b);

// 墙面涂料：色差 + 底部和窗下的雨水污渍
function plaster(mat, grime = 0.35) {
  return patch(mat, { decl: 'uniform float uGrime;', uniforms: { uGrime: { value: grime } }, frag: `
    vec2 puv=triuv(vW,vWN);float n1=fbm(puv*.55);float n2=vnoise(puv*7.);
    diffuseColor.rgb*=1.+(n1-.5)*.1+(n2-.5)*.035;
    float vert=1.-abs(vWN.y);
    float streak=smoothstep(.6,.95,vnoise(vec2(puv.x*3.,vW.y*.22+n1*.8)))*vert;
    float gnd=smoothstep(1.1,0.,vW.y)*vert;
    diffuseColor.rgb*=1.-uGrime*(.45*gnd+.2*streak);` });
}
// 铺装：错缝石板 + 砖缝
function paving(mat, a, b, grout, tile) {
  return patch(mat, {
    decl: 'uniform vec3 uA,uB,uG;uniform vec2 uTile;',
    uniforms: { uA: { value: v3(col(a)) }, uB: { value: v3(col(b)) }, uG: { value: v3(col(grout)) }, uTile: { value: new THREE.Vector2(...tile) } },
    replaceColor: true, frag: `
    vec2 p=vW.xz/uTile;float row=floor(p.y);p.x+=mod(row,2.)*.5;vec2 id=floor(p),f=fract(p);
    vec2 dd=min(f,1.-f)*uTile;float e=min(dd.x,dd.y);float fw=fwidth(e)+1e-4;
    float g=1.-smoothstep(.012-fw,.012+fw,e);
    vec3 t=mix(uA,uB,hash12(id))*(.9+.18*hash12(id+7.31))*(.92+.16*fbm(vW.xz*1.7));
    diffuseColor.rgb=mix(t,uG,g);` });
}
// 地面：草地 / 沙土 / 沥青 / 跑道
function ground(mat, a, b, c, scale, speckle) {
  return patch(mat, {
    decl: 'uniform vec3 uA,uB,uC;uniform float uS,uSp;',
    uniforms: { uA: { value: v3(col(a)) }, uB: { value: v3(col(b)) }, uC: { value: v3(col(c)) }, uS: { value: scale }, uSp: { value: speckle } },
    replaceColor: true, frag: `
    vec2 p=vW.xz;float n1=fbm(p*uS*.15),n2=fbm(p*uS),n3=vnoise(p*9.);
    vec3 cc=mix(uA,uB,smoothstep(.3,.7,n2));cc=mix(cc,uC,smoothstep(.55,.8,n1)*.75);
    diffuseColor.rgb=cc*(1.+(n3-.5)*uSp);` });
}
// 铁丝网 / 竖条栏杆：UV 以米为单位，alpha 镂空
function mesh(mat, color, cell, wire, bars = false) {
  mat.side = THREE.DoubleSide; mat.alphaTest = 0.5; mat.color = col(color);
  return patch(mat, {
    decl: 'uniform float uCell,uWire;', uniforms: { uCell: { value: cell }, uWire: { value: wire } },
    vert: 'vUv2=uv;', frag: `
    vec2 q=vUv2/uCell;float edge;
    ${bars ? 'edge=.5-abs(fract(q.x)-.5);' : 'vec2 d=vec2(q.x+q.y,q.x-q.y)*.7071;vec2 f=abs(fract(d)-.5);edge=.5-max(f.x,f.y);'}
    float w=uWire/uCell;float fw=fwidth(edge)+1e-4;w=max(w,fw*.7);
    diffuseColor.a=1.-smoothstep(w-fw*.5,w+fw*.5,edge);` });
}

// 樱花 / 绿树的花簇贴图：2×2 四种变体，透明度 = 花簇形状，R = 花团内的明暗
function puffAtlas() {
  const S = 512, c = document.createElement('canvas'); c.width = c.height = S;
  const g = c.getContext('2d'); let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let q = 0; q < 4; q++) {
    const ox = (q % 2) * S / 2, oy = Math.floor(q / 2) * S / 2, h = S / 4;
    for (let i = 0; i < 46; i++) {
      const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd()) * h * 0.72;
      const x = ox + h + Math.cos(a) * r, y = oy + h + Math.sin(a) * r, pr = h * (0.1 + rnd() * 0.13);
      const gr = g.createRadialGradient(x - pr * .3, y - pr * .3, 0, x, y, pr);
      gr.addColorStop(0, 'rgb(255,255,255)'); gr.addColorStop(1, 'rgb(110,110,110)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y, pr, 0, Math.PI * 2); g.fill();
    }
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; return t;
}
const PUFF = puffAtlas();
function foliage(mat, a, b, dark) {
  Object.assign(mat, { side: THREE.DoubleSide, alphaTest: 0.5, vertexColors: true, roughness: 0.85 });
  mat.color = new THREE.Color(1, 1, 1);
  return patch(mat, {
    decl: 'uniform sampler2D uPuff;uniform vec3 uA,uB,uD;',
    uniforms: { uPuff: { value: PUFF }, uA: { value: v3(col(a)) }, uB: { value: v3(col(b)) }, uD: { value: v3(col(dark)) } },
    vert: `vUv2=uv;float ww=sin(uTime*1.3+vW.x*.25+vW.z*.2)*.6+sin(uTime*2.9+vW.y*.9+vW.x*.5)*.4;
      transformed+=vec3(1.,.2,.55)*ww*.05*color.b;`,
    replaceColor: true, frag: `
    float rnd=vColor.r,ao=vColor.g;
    vec2 off=vec2(step(.5,fract(rnd*7.)),step(.5,rnd))*.5;
    vec4 pf=texture2D(uPuff,vUv2*.5+off);
    float cv=vnoise(vUv2*8.+rnd*5.);
    vec3 cc=mix(uA,uB,cv*.6+(1.-pf.r)*.4);cc=mix(uD,cc,mix(.5,1.,ao));cc*=.9+.2*rnd;
    diffuseColor=vec4(cc,pf.a);` });
}
function flowerBush(mat) {
  Object.assign(mat, { side: THREE.DoubleSide, alphaTest: 0.5, vertexColors: true, roughness: 0.8 });
  mat.color = new THREE.Color(1, 1, 1);
  return patch(mat, {
    decl: 'uniform sampler2D uPuff;', uniforms: { uPuff: { value: PUFF } },
    vert: 'vUv2=uv;', replaceColor: true, frag: `
    float rnd=fract(dot(vColor.rgb,vec3(12.9,78.2,37.7)));vec4 pf=texture2D(uPuff,vUv2*.5);
    float fl=smoothstep(.7,.74,vnoise(vUv2*19.+rnd*7.+3.));
    vec3 leaf=mix(vec3(.03,.1,.025),vec3(.13,.32,.06),vnoise(vUv2*9.+rnd*4.))*mix(1.,.55,vUv2.y);
    diffuseColor=vec4(mix(leaf,vColor.rgb,fl*(1.-vUv2.y*.4)),pf.a);` });
}

// 夜里会亮的材质：[名字, 发光颜色, 白天强度, 夜间强度, 类别]
const GLOW = {
  glass_cool: ['#e4f0ff', 0, 1.7, 'win'], glass_warm: ['#ffd8a0', 0, 1.6, 'win'], window_house: ['#ffcf8f', 0, 1.6, 'win'],
  curtain_lit: ['#fff0d8', 0, 1.0, 'win'], room_wall_lit: ['#fff6ea', .12, .55, 'win'], room_ceiling_lit: ['#ffffff', .2, .9, 'win'],
  room_floor_lit: ['#c9a27a', .08, .35, 'win'], ceiling_light: ['#eef6ff', 1.4, 4, 'win'], vending_panel: ['#eaf5ff', .6, 2.6, 'win'],
  lamp_glass: ['#ffc47e', 0, 7, 'lamp'], lamp_led: ['#e6f0ff', 0, 6, 'lamp'], exit_sign: ['#3cff8a', 1.2, 3, 'lamp'],
};
const glowMats = [];

function makeMaterial(src) {
  const n = src.name;
  const m = new THREE.MeshStandardMaterial({ name: n, color: src.color, roughness: src.roughness ?? 0.8, metalness: src.metalness ?? 0 });
  if (GLOW[n]) {
    m.emissive = col(GLOW[n][0]); glowMats.push([m, ...GLOW[n].slice(1)]);
  }
  const PL = ['wall_cream', 'wall_white', 'wall_gym', 'band', 'plinth', 'concrete', 'slab', 'stone', 'block_wall', 'pole_concrete', 'pipe_cover',
    'house_beige', 'house_white', 'house_gray', 'house_blue', 'house_brown'];
  if (PL.includes(n)) return plaster(m, n === 'band' ? 0.18 : n === 'plinth' ? 0.5 : 0.35);
  switch (n) {
    case 'paving': return paving(m, '#a6a097', '#b8ad9f', '#6e6a64', [0.6, 0.3]);
    case 'paving_plaza': return paving(m, '#cbbca8', '#b7a08a', '#7f7468', [0.5, 0.5]);
    case 'sidewalk': return paving(m, '#9e9c98', '#aaa8a4', '#75736f', [0.3, 0.3]);
    case 'roof_concrete': return paving(m, '#a9a8a3', '#b5b2ab', '#7d7b77', [0.9, 0.9]);
    case 'pool_tile': return paving(m, '#d9eef2', '#cbe6ec', '#9fc3cc', [0.25, 0.25]);
    case 'grass': return ground(m, '#5f8a3a', '#4c7a2c', '#8c9a4c', 0.25, 0.25);
    case 'dirt': return ground(m, '#c4ab8a', '#b59c7d', '#a88d70', 0.35, 0.18);
    case 'asphalt': return ground(m, '#44474b', '#4d5054', '#3a3c40', 0.4, 0.3);
    case 'track': return ground(m, '#a8553f', '#9a4c3a', '#8d4636', 0.5, 0.18);
    case 'soil': return ground(m, '#4d3a2c', '#3f2f24', '#5a4634', 1.5, 0.3);
    case 'sakura': return foliage(m, '#ffe4ee', '#f6aac4', '#e2aec3');
    case 'leaf_green': return foliage(m, '#7aa24e', '#557f37', '#1f3a22');
    case 'flower_bush': return flowerBush(m);
    case 'chainlink': return mesh(m, '#3e6b56', 0.07, 0.0045);
    case 'chainlink_silver': return mesh(m, '#a7abae', 0.06, 0.0045);
    case 'net_white': return mesh(m, '#ecebe6', 0.12, 0.006);
    case 'bars': return mesh(m, '#23272b', 0.13, 0.012, true);
    case 'glass': case 'glass_cool': case 'glass_warm': case 'window_house':
      m.color = col('#1b242c'); m.roughness = 0.05; m.metalness = 0.3; return m;
    case 'glass_clear':
      Object.assign(m, { transparent: true, opacity: 0.16, roughness: 0.03, metalness: 0.1, depthWrite: false, side: THREE.DoubleSide });
      m.color = col('#c7dbe4'); return m;
    case 'water': m.color = col('#3aa3c2'); m.roughness = 0.05; m.metalness = 0.1; return m;
    case 'hedge': return ground(m, '#52803d', '#2e5426', '#3f6a30', 3.0, 0.5);
    case 'metal_roof': return patch(m, { frag: 'float sf=abs(fract(vW.z/.55)-.5);diffuseColor.rgb*=1.-.12*smoothstep(.3,.46,sf)+.25*smoothstep(.44,.5,sf);' });
    case 'flower': case 'bike_paint': case 'vending_body': case 'lane_rope': m.vertexColors = true; return m;
  }
  return m;
}

// ------------------------------------------------------------ 天空（移植自 Godot 版 sky.gdshader）
const skyU = {
  top: { value: new THREE.Color() }, hor: { value: new THREE.Color() }, gnd: { value: new THREE.Color() }, glow: { value: new THREE.Color() },
  glowS: { value: 0.6 }, sunDir: { value: new THREE.Vector3(0, 1, 0) }, diskCos: { value: 0.9999 }, diskS: { value: 25 }, diskC: { value: new THREE.Color(1, 1, 1) },
  star: { value: 0 }, cov: { value: 0.45 }, clL: { value: new THREE.Color() }, clD: { value: new THREE.Color() }, cloudOff: { value: 0 },
};
const skyMat = new THREE.ShaderMaterial({
  uniforms: skyU, side: THREE.BackSide, depthWrite: false, fog: false,
  vertexShader: 'varying vec3 vDir;void main(){vDir=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);gl_Position.z=gl_Position.w;}',
  fragmentShader: `uniform vec3 top,hor,gnd,glow,sunDir,diskC,clL,clD;uniform float glowS,diskCos,diskS,star,cov,cloudOff;varying vec3 vDir;
  ${NOISE}
  float hash13(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
  void main(){vec3 d=normalize(vDir);float h=d.y;float hz=pow(1.-clamp(h,0.,1.),3.5);vec3 c=mix(top,hor,hz);
   if(h<0.)c=mix(hor,gnd,smoothstep(0.,.12,-h));
   float cl=0.;if(h>0.){vec2 cp=d.xz/(h+.12)*.9+vec2(cloudOff,cloudOff*.37);float n1=fbm(cp*.55),n2=fbm(cp*1.9+vec2(3.1,7.7));
    cl=smoothstep(1.-cov,1.25-cov,n1*.8+n2*.35)*smoothstep(0.,.18,h);c=mix(c,mix(clL,clD,smoothstep(.35,.9,n2)),cl*.9);}
   float cs=max(dot(d,sunDir),0.);c+=glow*(pow(cs,6.)*.45+pow(cs,48.)*.55)*glowS*(.35+.65*hz)*(1.-cl*.4);
   c+=diskC*smoothstep(diskCos-3e-5,diskCos+1e-5,cs)*diskS*step(0.,h)*(1.-cl*.85);
   if(star>0.&&h>0.){vec3 sp=d*230.;vec3 ce=floor(sp);float r=hash13(ce);c+=vec3(step(.9975,r)*smoothstep(.45,0.,length(fract(sp)-.5)))*star*(.4+.6*hash13(ce+3.))*smoothstep(.02,.25,h)*(1.-cl);}
   gl_FragColor=vec4(c,1.);
   #include <tonemapping_fragment>
   #include <colorspace_fragment>
  }`,
});
const sky = new THREE.Mesh(new THREE.SphereGeometry(3000, 48, 24), skyMat);
sky.frustumCulled = false; sky.renderOrder = -1; scene.add(sky);
const envScene = new THREE.Scene(); const envSky = new THREE.Mesh(new THREE.SphereGeometry(100, 32, 16), skyMat); envScene.add(envSky);
const pmrem = new THREE.PMREMGenerator(renderer);
let envRT = null, envAt = -99;
function updateEnv(t) {
  if (Math.abs(t - envAt) < 0.2) return;
  envAt = t;
  const rt = pmrem.fromScene(envScene, 0, 0.1, 500);
  scene.environment = rt.texture; if (envRT) envRT.dispose(); envRT = rt;
}

// ------------------------------------------------------------ 灯光
const sun = new THREE.DirectionalLight(0xffffff, 2);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.03;
Object.assign(sun.shadow.camera, { left: -55, right: 55, top: 55, bottom: -55, near: 1, far: 400 });
scene.add(sun, sun.target);
const hemi = new THREE.HemisphereLight(0xbfd4ff, 0x4a4a40, 0.8); scene.add(hemi);
scene.fog = new THREE.FogExp2(0xc8d8ea, 0.004);
const lampPool = [];
for (let i = 0; i < 10; i++) { const l = new THREE.PointLight(0xffc98c, 0, 12, 2); scene.add(l); lampPool.push(l); }

// ------------------------------------------------------------ 昼夜（关键帧同 Godot 版 day_night.gd）
const NIGHT = { top: '0b1633', hor: '263a66', gnd: '0d1119', glow: '2a3a66', glow_s: .15, sun: 'ffb27a', sun_e: 0, amb: .35, fog: '1d2b4a', fog_d: .003, expo: 1.35, lamp: 1, win: 1, star: 1, cl_l: '2e3a5c', cl_d: '151b30', cov: .35, moon: 1 };
const KEYS = [[0, NIGHT], [4.6, NIGHT],
  [5.4, { top: '24386e', hor: '7e7aa6', gnd: '22232c', glow: 'c48aa0', glow_s: .5, sun: 'ffb27a', sun_e: 0, amb: .45, fog: '6a6a8c', fog_d: .0038, expo: 1.2, lamp: .9, win: .7, star: .35, cl_l: '9a8cb0', cl_d: '4a4a6a', cov: .4, moon: .5 }],
  [6.3, { top: '4c78c2', hor: 'f2bca2', gnd: '4a4a52', glow: 'ffaa66', glow_s: 1.3, sun: 'ffb27a', sun_e: 1.3, amb: .7, fog: 'dcbcae', fog_d: .004, expo: 1, lamp: 0, win: .2, star: 0, cl_l: 'ffd9c2', cl_d: 'a48ca4', cov: .42, moon: 0 }],
  [8, { top: '5b93de', hor: 'cfe1f2', gnd: '5a5c60', glow: 'fff0d2', glow_s: .6, sun: 'fff0dc', sun_e: 2.3, amb: .95, fog: 'c9d9ea', fog_d: .0018, expo: 1, lamp: 0, win: 0, star: 0, cl_l: 'ffffff', cl_d: 'b9c5d9', cov: .45, moon: 0 }],
  [12, { top: '4d8be0', hor: 'c6dbf1', gnd: '5c5e62', glow: 'fff8ea', glow_s: .4, sun: 'fff8f0', sun_e: 2.6, amb: 1, fog: 'c7d7ea', fog_d: .0016, expo: .95, lamp: 0, win: 0, star: 0, cl_l: 'ffffff', cl_d: 'bfcadb', cov: .5, moon: 0 }],
  [15.3, { top: '5790dc', hor: 'd4e0ec', gnd: '5c5c5e', glow: 'ffeccc', glow_s: .55, sun: 'fff0da', sun_e: 2.45, amb: .95, fog: 'cdd8e6', fog_d: .0018, expo: .97, lamp: 0, win: 0, star: 0, cl_l: 'ffffff', cl_d: 'c4c9d6', cov: .48, moon: 0 }],
  [16.9, { top: '6a8ccc', hor: 'f5cc98', gnd: '5a4c42', glow: 'ffb466', glow_s: 1.4, sun: 'ffc78a', sun_e: 2.1, amb: .78, fog: 'e9cba6', fog_d: .003, expo: 1, lamp: 0, win: .15, star: 0, cl_l: 'ffd6a8', cl_d: 'a68c94', cov: .45, moon: 0 }],
  [17.8, { top: '4a5c9e', hor: 'ff9e6e', gnd: '3a3038', glow: 'ff7d45', glow_s: 1.7, sun: 'ff9a5a', sun_e: 1.25, amb: .58, fog: 'd99484', fog_d: .0036, expo: 1.08, lamp: .55, win: .6, star: 0, cl_l: 'ff9f78', cl_d: '6c5274', cov: .45, moon: 0 }],
  [18.6, { top: '1e3372', hor: '6a74b4', gnd: '1a1c28', glow: '9a7cb4', glow_s: .55, sun: 'ff9a5a', sun_e: 0, amb: .45, fog: '4a5a92', fog_d: .0035, expo: 1.3, lamp: 1, win: 1, star: .3, cl_l: '4c5486', cl_d: '2a3052', cov: .4, moon: .4 }],
  [19.6, NIGHT], [24, NIGHT]].map(([t, k]) => {
  const o = { t };
  for (const [key, v] of Object.entries(k)) o[key] = typeof v === 'string' ? col('#' + v) : v;
  return o;
});
function sample(t) {
  let i = 0; while (i < KEYS.length - 2 && KEYS[i + 1].t <= t) i++;
  const a = KEYS[i], b = KEYS[i + 1];
  let f = (t - a.t) / (b.t - a.t); f = f * f * (3 - 2 * f);
  const o = {};
  for (const k in a) o[k] = a[k] instanceof THREE.Color ? a[k].clone().lerp(b[k], f) : a[k] + (b[k] - a[k]) * f;
  return o;
}
const sunElev = (t) => 58 * Math.sin(Math.PI * (t - 6.1) / 12);
const sunAz = (t) => (t - 12) / 6 * 78;
const dirOf = (e, a) => { e *= Math.PI / 180; a *= Math.PI / 180; return new THREE.Vector3(-Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).normalize(); };
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
let night = 0;
function applyTime(t) {
  const k = sample(t), e = sunElev(t);
  let d;
  if (e > -3) {
    d = dirOf(e, sunAz(t)); sun.color.copy(k.sun); sun.intensity = k.sun_e * ss(-3, 4, e) * 1.15;
    skyU.diskCos.value = Math.cos(0.45 * Math.PI / 180); skyU.diskS.value = 28 * ss(-3, 1, e); skyU.diskC.value.copy(k.sun);
  } else {
    d = dirOf(42, -30); sun.color.set(0.62, 0.72, 1); sun.intensity = 0.35 * k.moon * ss(-3, -8, e);
    skyU.diskCos.value = Math.cos(0.8 * Math.PI / 180); skyU.diskS.value = 5 * k.moon; skyU.diskC.value.set(0.86, 0.9, 1);
  }
  skyU.sunDir.value.copy(d);
  for (const [u, kk] of [['top', 'top'], ['hor', 'hor'], ['gnd', 'gnd'], ['glow', 'glow'], ['clL', 'cl_l'], ['clD', 'cl_d']]) skyU[u].value.copy(k[kk]);
  skyU.glowS.value = k.glow_s; skyU.star.value = k.star; skyU.cov.value = k.cov;
  hemi.color.copy(k.top).lerp(new THREE.Color(1, 1, 1), 0.35); hemi.groundColor.copy(k.gnd); hemi.intensity = k.amb * 1.1;
  scene.fog.color.copy(k.fog); scene.fog.density = k.fog_d * 1.6;
  renderer.toneMappingExposure = k.expo;
  scene.environmentIntensity = 0.55 + k.amb * 0.45;
  night = k.lamp;
  for (const [m, day, nt, cat] of glowMats) m.emissiveIntensity = day + (nt - day) * (cat === 'lamp' ? k.lamp : k.win);
  sun.userData.dir = d;
  updateEnv(t);
  if (clock.hour) { clock.hour.rotation.z = -Math.PI * 2 * (t % 12) / 12; clock.minute.rotation.z = -Math.PI * 2 * (t % 1); }
  const h = Math.floor(t), mi = Math.floor((t - h) * 60);
  $('clock').innerHTML = `${String(h).padStart(2, '0')}:${String(mi).padStart(2, '0')}<span>${period(t)}</span>`;
}
const period = (t) => t < 5 || t >= 19.6 ? '夜晚' : t < 6.6 ? '清晨' : t < 10.5 ? '上午' : t < 14 ? '正午' : t < 16.6 ? '下午' : t < 18.1 ? '黄昏' : '蓝调时刻';

// ------------------------------------------------------------ 钟、校旗、文字、远山
const clock = {};
function canvasTex(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
function buildProps(info) {
  const [cx, cy, cz] = info.clock;
  const face = canvasTex(512, 512, (g, w) => {
    g.fillStyle = '#f2f0e6'; g.beginPath(); g.arc(256, 256, 250, 0, 7); g.fill();
    g.strokeStyle = '#15171a'; g.lineWidth = 14; g.beginPath(); g.arc(256, 256, 238, 0, 7); g.stroke();
    for (let i = 0; i < 60; i++) {
      const a = i / 60 * Math.PI * 2, big = i % 5 === 0;
      g.lineWidth = big ? 12 : 4; g.beginPath();
      g.moveTo(256 + Math.sin(a) * (big ? 180 : 205), 256 - Math.cos(a) * (big ? 180 : 205)); g.lineTo(256 + Math.sin(a) * 222, 256 - Math.cos(a) * 222); g.stroke();
    }
  });
  const fm = new THREE.MeshStandardMaterial({ map: face, transparent: true, roughness: 0.35, emissive: col('#fff4dc'), emissiveMap: face });
  glowMats.push([fm, 0, 0.7, 'win']);
  const fmesh = new THREE.Mesh(new THREE.CircleGeometry(1.45, 48), fm); fmesh.position.set(cx, cy, cz + 0.02); scene.add(fmesh);
  const handMat = new THREE.MeshStandardMaterial({ color: '#16181b', roughness: 0.5 });
  const hand = (len, wid, dz) => { const p = new THREE.Group(); p.position.set(cx, cy, cz + dz); const m = new THREE.Mesh(new THREE.BoxGeometry(wid, len, 0.03), handMat); m.position.y = len * 0.4; p.add(m); scene.add(p); return p; };
  clock.hour = hand(0.78, 0.1, 0.06); clock.minute = hand(1.12, 0.065, 0.1);
  // 校旗：顶点波动
  const flagTex = canvasTex(256, 170, (g, w, h) => {
    g.fillStyle = '#22325f'; g.fillRect(0, 0, w, h); g.fillStyle = '#f4efe0'; g.strokeStyle = '#f4efe0'; g.lineWidth = 3;
    g.beginPath(); g.arc(w / 2, h / 2, 50, 0, 7); g.stroke(); g.beginPath();
    for (let i = 0; i < 10; i++) { const r = i % 2 ? 16 : 38, a = i / 10 * Math.PI * 2 - Math.PI / 2; g.lineTo(w / 2 + Math.cos(a) * r, h / 2 + Math.sin(a) * r); }
    g.fill();
  });
  const flagMat = patch(new THREE.MeshStandardMaterial({ map: flagTex, side: THREE.DoubleSide, roughness: 0.8 }), {
    vert: 'float k=uv.x;transformed.z+=sin(uTime*4.2-uv.x*6.5)*.16*k;transformed.y+=sin(uTime*3.1-uv.x*4.)*.04*k;' });
  const flag = new THREE.Mesh(new THREE.PlaneGeometry(1.8, 1.2, 16, 4), flagMat);
  flag.position.set(...info.flag); flag.castShadow = true; scene.add(flag);
  for (const s of info.sign) {
    const lines = s.text.split('\n'), vert = lines.length > 1;
    const tex = canvasTex(vert ? 128 : 512, vert ? 640 : 128, (g, w, h) => {
      g.fillStyle = vert ? '#1d1b19' : '#e3cc94'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.font = `700 ${vert ? 104 : 96}px "Noto Serif SC","Noto Sans SC",serif`;
      if (vert) lines.forEach((ch, i) => g.fillText(ch, w / 2, 64 + i * 128)); else g.fillText(s.text, w / 2, h / 2);
    });
    const hgt = vert ? s.size * 5 : s.size, wid = vert ? hgt / 5 : hgt * 4;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(wid, hgt), new THREE.MeshStandardMaterial({ map: tex, transparent: true, roughness: 0.6 }));
    m.position.set(...s.pos); m.rotation.y = s.yaw; scene.add(m);
  }
  const hillMat = new THREE.MeshStandardMaterial({ color: '#5a6b5e', roughness: 1 });
  for (const h of info.hills || []) { const m = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), hillMat); m.position.set(h[0], h[1], h[2]); m.scale.set(h[3], h[4], h[5]); scene.add(m); }
}

// ------------------------------------------------------------ 角色（纸片人）
const walker = { route: [], dist: 60, dir: 1, speed: 1.25, wait: 0, moving: true, pos: new THREE.Vector3(), mdir: new THREE.Vector3(1, 0, 0), total: 0 };
const girl = { anims: {}, anim: 'idle', frame: 0, acc: 0 };
async function loadCharacter() {
  const meta = await (await fetch('assets/sprites/character.json')).json();
  const loader = new THREE.TextureLoader();
  const pix = 1.55 / meta.character_px;
  for (const a of ['walk_r', 'walk_l', 'idle']) {
    const info = meta[a];
    const texs = await Promise.all(info.frames.map((f) => loader.loadAsync('assets/sprites/' + f)));
    texs.forEach((t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; });
    girl.anims[a] = { texs, w: info.width_px * pix, h: texs[0].image.height * pix, ax: info.anchor_x_px * pix, adv: info.frame_advance_px * pix };
  }
  girl.pad = meta.bottom_pad_px * pix;
  const mat = new THREE.MeshStandardMaterial({ map: girl.anims.idle.texs[0], alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.8 });
  girl.mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
  girl.mesh.castShadow = true;
  girl.mesh.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: mat.map, alphaTest: 0.5 });
  girl.holder = new THREE.Group(); girl.holder.add(girl.mesh); scene.add(girl.holder);
  setAnim('idle');
}
function setAnim(a) {
  if (!girl.anims[a]) return;
  if (girl.anim !== a) { girl.anim = a; girl.frame = 0; girl.acc = 0; }
  const A = girl.anims[a];
  girl.mesh.scale.set(A.w, A.h, 1);
  girl.mesh.position.set(A.w / 2 - A.ax, A.h / 2 - girl.pad, 0);
}
function setFrame() {
  const A = girl.anims[girl.anim], t = A.texs[girl.frame % A.texs.length];
  girl.mesh.material.map = t; girl.mesh.customDepthMaterial.map = t;
}
function stepWalker(dt) {
  const r = walker.route; if (r.length < 2) return;
  if (walker.wait > 0) { walker.wait -= dt; walker.moving = false; }
  else {
    walker.moving = true; walker.dist += walker.speed * dt * walker.dir;
    if (walker.dist >= walker.total) { walker.dist = walker.total; walker.dir = -1; walker.wait = 3.5; }
    else if (walker.dist <= 0) { walker.dist = 0; walker.dir = 1; walker.wait = 3.5; }
  }
  const a = r[0], b = r[r.length - 1];
  walker.pos.copy(a).lerp(b, walker.dist / walker.total);
  walker.mdir.copy(b).sub(a).normalize().multiplyScalar(walker.dir);
  if (!girl.holder) return;
  girl.holder.position.copy(walker.pos);
  girl.holder.rotation.y = Math.atan2(camera.position.x - walker.pos.x, camera.position.z - walker.pos.z);
  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const goingRight = walker.mdir.dot(right) >= 0;
  setAnim(walker.moving ? (goingRight ? 'walk_r' : 'walk_l') : 'idle');
  const A = girl.anims[girl.anim];
  if (walker.moving) {
    girl.acc += dt * walker.speed / A.adv;
    while (girl.acc >= 1) { girl.acc -= 1; girl.frame++; }
  }
  setFrame();
}

// ------------------------------------------------------------ 花瓣 / 萤火
function particles(count, size, tex, additive) {
  const g = new THREE.BufferGeometry(), p = new Float32Array(count * 3), s = new Float32Array(count);
  for (let i = 0; i < count; i++) { p[i * 3] = (Math.random() - .5) * 44; p[i * 3 + 1] = Math.random() * 12; p[i * 3 + 2] = (Math.random() - .5) * 30; s[i] = Math.random(); }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('seed', new THREE.BufferAttribute(s, 1));
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, uSize: { value: size }, uCol: { value: new THREE.Color(additive ? '#ffe08a' : '#ffd2df') }, uAlpha: { value: 1 } },
    transparent: true, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
    vertexShader: `attribute float seed;uniform float uTime,uSize;varying float vS;
      void main(){vS=seed;vec4 mv=modelViewMatrix*vec4(position,1.);float dz=-mv.z;gl_PointSize=min(uSize*(.6+.8*seed)*900./dz,16.);gl_Position=projectionMatrix*mv;if(dz<1.5)gl_Position=vec4(2.,2.,2.,1.);}`,
    fragmentShader: additive
      ? `uniform vec3 uCol;uniform float uAlpha,uTime;varying float vS;void main(){float d=length(gl_PointCoord-.5);float tw=.5+.5*sin(uTime*3.+vS*40.);gl_FragColor=vec4(uCol*3.,smoothstep(.5,0.,d)*uAlpha*tw);}`
      : `uniform vec3 uCol;uniform float uTime;varying float vS;void main(){float a=uTime*(1.+vS*2.)+vS*20.;vec2 q=gl_PointCoord-.5;q=mat2(cos(a),-sin(a),sin(a),cos(a))*q;q.x*=1.9;
        if(length(q)>.42)discard;gl_FragColor=vec4(uCol*(.85+.15*vS),1.);}`,
  });
  const pts = new THREE.Points(g, m); pts.frustumCulled = false; scene.add(pts); return pts;
}
let petals, flies;
function moveParticles(pts, dt, fall, origin) {
  const p = pts.geometry.attributes.position, s = pts.geometry.attributes.seed;
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i), y = p.getY(i), z = p.getZ(i); const k = s.getX(i);
    if (fall) { x += (0.35 + Math.sin(U.uTime.value * 0.7 + k * 30) * 0.3) * dt; y -= (0.35 + k * 0.25) * dt; z += Math.cos(U.uTime.value * 0.5 + k * 20) * 0.2 * dt; }
    else { x += Math.sin(U.uTime.value * 0.6 + k * 50) * 0.3 * dt; y += Math.cos(U.uTime.value * 0.8 + k * 30) * 0.15 * dt; z += Math.sin(U.uTime.value * 0.5 + k * 70) * 0.3 * dt; }
    const lx = x - origin.x, lz = z - origin.z;
    if (lx > 22) x -= 44; if (lx < -22) x += 44; if (lz > 15) z -= 30; if (lz < -15) z += 30;
    if (fall && y < 0) y += 12; if (!fall && (y < 0.2 || y > 3)) y = 0.3 + k * 2.4;
    p.setXYZ(i, x, y, z);
  }
  p.needsUpdate = true;
}

// ------------------------------------------------------------ 镜头
let mode = 'track', shots = [], shotI = 0, shotT = 0;
const controls = new OrbitControls(camera, canvas); controls.enabled = false; controls.enableDamping = true; controls.maxPolarAngle = Math.PI * 0.495;
const camPos = new THREE.Vector3(), camLook = new THREE.Vector3(); let snap = true;
function setMode(m) {
  mode = m; snap = true; shotT = 0;
  controls.enabled = m === 'free';
  document.body.classList.toggle('free', m === 'free');
  if (m === 'free') { controls.target.copy(walker.pos).add(new THREE.Vector3(0, 4, -12)); camera.position.set(walker.pos.x - 30, 22, 38); }
  if (m === 'tour') toast('巡游 · ' + shots[shotI].name);
  for (const b of document.querySelectorAll('#cams button')) b.classList.toggle('on', b.dataset.cam === m);
}
function stepCamera(dt, el) {
  if (mode === 'track') {
    const w = walker.pos, mx = walker.mdir.x;
    const want = new THREE.Vector3(w.x + mx * 0.9, w.y + 1.3, w.z + 7), look = new THREE.Vector3(w.x + mx * 1.2, w.y + 1.0, w.z);
    if (snap) { camPos.copy(want); camLook.copy(look); snap = false; }
    camPos.lerp(want, 1 - Math.exp(-dt * 1.8)); camLook.lerp(look, 1 - Math.exp(-dt * 2.6));
    const sway = new THREE.Vector3(Math.sin(el * .63) * .05 + Math.sin(el * 1.7) * .015, Math.sin(el * .81) * .035, 0);
    camera.fov = 36; camera.position.copy(camPos).add(sway); camera.lookAt(camLook.clone().addScaledVector(sway, 0.4));
  } else if (mode === 'tour') {
    shotT += dt;
    if (shotT > 11) { shotT = 0; shotI = (shotI + 1) % shots.length; toast('巡游 · ' + shots[shotI].name); }
    const s = shots[shotI], e = 0.5 - 0.5 * Math.cos(Math.PI * shotT / 11);
    camera.fov = s.fov; camera.position.lerpVectors(s.from, s.to, e); camera.lookAt(new THREE.Vector3().lerpVectors(s.look_from, s.look_to, e));
  } else { camera.fov = 55; controls.update(); }
  camera.updateProjectionMatrix();
}

// ------------------------------------------------------------ 界面
let tod = 16.8, paused = false, speed = 0.05;
const slider = $('time');
let toastT = null;
function toast(s) { const el = $('toast'); el.textContent = s; el.style.opacity = 1; clearTimeout(toastT); toastT = setTimeout(() => (el.style.opacity = 0), 2200); }
slider.addEventListener('input', () => { tod = +slider.value; applyTime(tod); });
$('play').addEventListener('click', () => { paused = !paused; $('play').textContent = paused ? '▶' : '❚❚'; $('play').setAttribute('aria-label', paused ? '继续时间' : '暂停时间'); });
for (const b of document.querySelectorAll('#presets button')) b.addEventListener('click', () => { tod = +b.dataset.t; slider.value = tod; applyTime(tod); toast('时间 → ' + b.textContent); });
for (const b of document.querySelectorAll('#cams button')) b.addEventListener('click', () => setMode(b.dataset.cam));
$('petals').addEventListener('click', (e) => { petals.visible = !petals.visible; e.currentTarget.classList.toggle('on', petals.visible); });
$('bars').addEventListener('click', (e) => { document.body.classList.toggle('nobars'); e.currentTarget.classList.toggle('on'); });
$('hq').addEventListener('click', (e) => {
  const on = !e.currentTarget.classList.contains('on'); e.currentTarget.classList.toggle('on', on);
  bloom.enabled = on; renderer.setPixelRatio(on ? Math.min(devicePixelRatio, 1.5) : 0.75); sun.shadow.mapSize.set(on ? 4096 : 1024, on ? 4096 : 1024);
  sun.shadow.map?.dispose(); sun.shadow.map = null; composer.setSize(innerWidth, innerHeight);
});
addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT') return;
  if (e.key === ' ') { e.preventDefault(); $('play').click(); }
  if (e.key === 'Tab') { e.preventDefault(); setMode({ track: 'tour', tour: 'free', free: 'track' }[mode]); }
  const i = '12345'.indexOf(e.key); if (i >= 0) document.querySelectorAll('#presets button')[i].click();
});

// ------------------------------------------------------------ 加载
async function fetchWithProgress(url, onp) {
  const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status);
  const total = +r.headers.get('content-length') || 0, reader = r.body.getReader(), parts = []; let got = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; parts.push(value); got += value.length; onp(got, total); }
  const out = new Uint8Array(got); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out.buffer;
}
async function main() {
  const info = await (await fetch('assets/scene.json')).json();
  walker.route = info.route.map((p) => new THREE.Vector3(...p));
  walker.total = walker.route[0].distanceTo(walker.route[walker.route.length - 1]);
  shots = info.shots.map((s) => ({ ...s, from: new THREE.Vector3(...s.from), to: new THREE.Vector3(...s.to), look_from: new THREE.Vector3(...s.look_from), look_to: new THREE.Vector3(...s.look_to) }));
  const loader = new GLTFLoader();
  await MeshoptDecoder.ready; loader.setMeshoptDecoder(MeshoptDecoder);
  // 模型以 base64 存在一个 .js 文件里（托管服务只接受网页类文件），这里取回来解码成二进制
  const raw = await fetchWithProgress('assets/campus_glb.js', (got, total) => {
    const mb = (got / 1048576).toFixed(1);
    lmsg.textContent = `正在搬运校舍…… ${mb} MB` + (total ? ` / ${(total / 1048576).toFixed(1)} MB` : '');
    if (total) lbar.style.width = (got / total * 90).toFixed(1) + '%';
  });
  lmsg.textContent = '正在铺樱花……';
  const txt = new TextDecoder().decode(raw);
  const b64 = txt.slice(txt.indexOf('"') + 1, txt.lastIndexOf('"'));
  const bin = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const buf = bin.buffer;
  const gltf = await loader.parseAsync(buf, './assets/');
  const cache = new Map();
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const src = o.material;
    if (!cache.has(src.name)) cache.set(src.name, makeMaterial(src));
    o.material = cache.get(src.name);
    const n = src.name;
    o.castShadow = !['glass_clear', 'grass', 'paving', 'paving_plaza', 'dirt', 'track', 'asphalt', 'sidewalk', 'chainlink', 'chainlink_silver', 'net_white', 'bars', 'paint'].includes(n);
    o.receiveShadow = true;
    if (n === 'sakura' || n === 'leaf_green') o.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, alphaMap: PUFF, alphaTest: 0.5 });
  });
  scene.add(gltf.scene);
  buildProps(info);
  for (const l of info.lamps) lampPool.forEach(() => {});
  walker.lamps = info.lamps.map((l) => ({ p: new THREE.Vector3(l[0], l[1], l[2]), c: col('#' + l[3]), e: l[4], r: l[5] }));
  lbar.style.width = '95%'; lmsg.textContent = '角色就位……';
  await loadCharacter();
  petals = particles(1100, 0.06, null, false);
  flies = particles(140, 0.09, null, true);
  applyTime(tod);
  lbar.style.width = '100%';
  setTimeout(() => { $('loader').style.opacity = 0; setTimeout(() => $('loader').remove(), 900); }, 200);
  let last = performance.now(), el = 0;
  renderer.setAnimationLoop((now) => {
    const dt = Math.min(0.05, (now - last) / 1000); last = now; el += dt; U.uTime.value = el;
    if (!paused) { tod = (tod + dt * speed) % 24; slider.value = tod; applyTime(tod); }
    skyU.cloudOff.value += dt * 0.006;
    stepWalker(dt); stepCamera(dt, el);
    sky.position.copy(camera.position);
    // 阴影跟着镜头附近走
    const focus = mode === 'track' ? walker.pos : controls.enabled ? controls.target : camera.position.clone().add(camera.getWorldDirection(new THREE.Vector3()).multiplyScalar(30));
    sun.target.position.copy(focus); sun.position.copy(focus).addScaledVector(sun.userData.dir, 150);
    // 夜里把点光源分给离镜头最近的路灯
    const lit = walker.lamps.map((l) => [l, l.p.distanceToSquared(camera.position)]).sort((a, b) => a[1] - b[1]);
    lampPool.forEach((pl, i) => { const L = lit[i]?.[0]; if (!L || night < 0.02) { pl.intensity = 0; return; } pl.position.copy(L.p); pl.color.copy(L.c); pl.distance = L.r * 1.3; pl.intensity = L.e * night * 14; });
    const fwd = camera.getWorldDirection(new THREE.Vector3()); fwd.y = 0; fwd.normalize();
    const origin = camera.position.clone().addScaledVector(fwd, 9);
    moveParticles(petals, dt, true, origin); moveParticles(flies, dt, false, origin);
    flies.material.uniforms.uAlpha.value = night; flies.visible = night > 0.02;
    composer.render();
  });
}
main().catch(fail);
}
