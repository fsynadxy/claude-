// 城市楼宇外立面（配合 MultiMesh 使用，一个材质画出成千上万栋不一样的楼）
//
// 每个实例的参数：
//   实例颜色 COLOR.rgb  墙面颜色；COLOR.a  开间宽度（0~1 → 1.4~4.2 米）
//   INSTANCE_CUSTOM.x   立面风格：0 普通窗洞  1 公寓阳台  2 办公带形窗  3 玻璃幕墙
//                                  4 独栋住宅  5 设备间（几乎没窗）  6 招牌  7 坡屋顶瓦
//   INSTANCE_CUSTOM.y   层高（米）
//   INSTANCE_CUSTOM.z   随机种子
//   INSTANCE_CUSTOM.w   玻璃色调（小数部分 0~1）；整数部分 = 1 表示首层是商铺
// 立面坐标直接从实例的缩放换算成米，所以同一个单位立方体缩放成任何尺寸，窗格都是真实大小。
// 远处窗格小于一两个像素时会渐变成平均色（不闪烁），夜里亮灯的窗也会融成一片城市的光。
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform float night = 0.0;
uniform bool round_mesh = false;
uniform bool roof_mesh = false;
// Blender 地标模型用：参数来自材质而不是 MultiMesh 实例，立面坐标来自模型 UV（单位米）
uniform bool use_uv = false;
uniform vec4 uv_params = vec4(3.0, 4.0, 1.0, 0.2);
uniform vec4 uv_wall : source_color = vec4(0.6, 0.64, 0.68, 0.04);

varying vec3 wpos;
varying flat vec3 v_scale;
varying flat vec4 v_par;
varying vec3 v_onrm;
varying vec3 v_opos;
varying vec2 v_fuv;
varying float v_facew;

void vertex() {
	v_scale = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz));
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_par = INSTANCE_CUSTOM;
	v_onrm = NORMAL;
	vec3 p = VERTEX * v_scale;
	v_opos = p;
	if (use_uv) {
		v_scale = vec3(1.0, 100000.0, 1.0);
		v_par = uv_params;
		v_fuv = vec2(UV.x, 1.0 - UV.y);
		v_facew = 100000.0;
		v_opos = VERTEX;
	} else if (round_mesh) {
		float a = atan(VERTEX.z, VERTEX.x);
		v_fuv = vec2(a * v_scale.x * 0.5, p.y);
		v_facew = 3.14159265 * v_scale.x;
	} else if (abs(NORMAL.x) > 0.5) {
		v_fuv = vec2(-p.z * sign(NORMAL.x) + v_scale.z * 0.5, p.y);
		v_facew = v_scale.z;
	} else {
		v_fuv = vec2(p.x * sign(NORMAL.z) + v_scale.x * 0.5, p.y);
		v_facew = v_scale.x;
	}
}

// 抗锯齿的矩形遮罩：lo..hi 之间为 1
float band(float x, float lo, float hi) {
	float w = max(fwidth(x), 1e-4);
	return clamp((x - lo) / w + 0.5, 0.0, 1.0) * clamp((hi - x) / w + 0.5, 0.0, 1.0);
}

vec3 glass_tint(float t) {
	vec3 a = vec3(0.16, 0.24, 0.30);   // 蓝绿
	vec3 b = vec3(0.13, 0.15, 0.18);   // 深灰
	vec3 c = vec3(0.26, 0.22, 0.17);   // 古铜
	vec3 d = vec3(0.30, 0.34, 0.38);   // 银灰
	if (t < 0.33) return mix(a, b, t * 3.0);
	if (t < 0.66) return mix(b, c, (t - 0.33) * 3.0);
	return mix(c, d, (t - 0.66) * 3.0);
}

vec3 lit_color(float h, float style) {
	vec3 warm = vec3(1.0, 0.72, 0.42);
	vec3 neutral = vec3(1.0, 0.88, 0.70);
	vec3 cool = vec3(0.82, 0.92, 1.0);
	if (style == 2.0 || style == 3.0) {
		return mix(cool, neutral, step(0.7, h));
	}
	return mix(warm, neutral, step(0.6, h)) * (h > 0.93 ? vec3(0.75, 0.85, 1.25) : vec3(1.0));
}

void shade(vec4 col, vec3 wp, vec3 scl, vec4 par, vec3 onrm, vec3 opos, vec2 fuv, float facew,
		inout vec3 alb, inout float rough, inout float metal, inout float spec, inout vec3 emis) {
	float style = floor(par.x + 0.5);
	float fh = max(par.y, 2.4);
	float seed = par.z;
	float tint = fract(par.w);
	bool shop = par.w >= 1.0;
	vec3 wall = col.rgb;
	float top = scl.y;

	// —— 坡屋顶 ——
	if (roof_mesh) {
		float rows = wp.y * 4.2 + vnoise(wp.xz * 0.6) * 0.15;
		float tile = 0.88 + 0.12 * smoothstep(0.75, 1.0, fract(rows));
		float n = vnoise(wp.xz * 1.7 + seed);
		alb = wall * tile * (0.9 + 0.15 * n);
		rough = 0.62;
		spec = 0.35;
		return;
	}

	// —— 平屋顶：防水层 + 一圈女儿墙压顶 ——
	if (onrm.y > 0.5 && !use_uv) {
		float edge;
		if (round_mesh) {
			edge = scl.x * 0.5 - length(opos.xz);
		} else {
			edge = min(scl.x * 0.5 - abs(opos.x), scl.z * 0.5 - abs(opos.z));
		}
		float n = fbm(wp.xz * 0.35 + seed);
		vec3 roof = mix(vec3(0.46, 0.47, 0.46), vec3(0.38, 0.44, 0.42), step(0.55, hash12(vec2(seed, 3.0))));
		roof *= 0.85 + 0.3 * n;
		float rim = 1.0 - smoothstep(0.3, 0.45, edge);
		alb = mix(roof, wall * 0.95, rim) * mix(1.0, 0.5, night);
		rough = 0.9;
		spec = 0.3;
		return;
	}

	// —— 立面 ——
	float bay_t = mix(1.4, 4.2, col.a);
	float nb = max(1.0, floor(facew / bay_t + 0.5));
	float bay = facew / nb;
	vec2 cell = vec2(fuv.x / bay, fuv.y / fh);
	vec2 id = floor(cell);
	vec2 f = fract(cell);
	float hw = hash12(id + vec2(seed * 7.13, seed * 3.71));
	float hf = hash12(vec2(id.y, seed * 5.3));
	bool front = onrm.z > 0.5 && !round_mesh;
	bool parapet = fuv.y > top - 0.9;
	bool ground_floor = id.y < 0.5;

	float win = 0.0;      // 玻璃
	float frame = 0.0;    // 窗框（浅色）
	float slab = 0.0;     // 阳台板 / 楼板线
	float rail = 0.0;     // 阳台栏板
	float lit_p = 0.0;    // 这一类窗夜里亮灯的比例
	float curtain = step(0.55, hw) * 0.6;

	if (style == 0.0) {
		win = band(f.x, 0.2, 0.8) * band(f.y, 0.3, 0.86);
		frame = band(f.x, 0.17, 0.83) * band(f.y, 0.27, 0.89) - win;
		lit_p = 0.42;
	} else if (style == 1.0) {
		if (front) {
			slab = band(f.y, 0.0, 0.09);
			rail = band(f.y, 0.09, 0.4);
			float door = band(f.x, 0.06, 0.94) * band(f.y, 0.4, 0.93);
			win = door;
			frame = band(f.x, 0.03, 0.97) * band(f.y, 0.38, 0.95) - door;
			// 竖向隔板
			slab = max(slab, (1.0 - band(f.x, 0.03, 0.97)) * band(f.y, 0.0, 0.42));
		} else {
			float on = step(0.35, hash12(vec2(id.x, seed)));
			win = band(f.x, 0.3, 0.7) * band(f.y, 0.45, 0.82) * on;
			frame = band(f.x, 0.27, 0.73) * band(f.y, 0.42, 0.85) * on - win;
		}
		lit_p = 0.5;
	} else if (style == 2.0) {
		win = band(f.y, 0.34, 0.92) * band(fract(f.x * 2.0), 0.04, 1.0);
		frame = band(f.y, 0.31, 0.95) - win;
		lit_p = 0.3;
	} else if (style == 3.0) {
		win = band(f.x, 0.035, 0.965) * band(f.y, 0.0, 1.0);
		slab = band(f.y, 0.0, 0.1) * 0.6;
		lit_p = 0.26;
	} else if (style == 4.0) {
		float on = step(0.4, hw);
		win = band(f.x, 0.24, 0.76) * band(f.y, 0.34, 0.82) * on;
		frame = band(f.x, 0.21, 0.79) * band(f.y, 0.31, 0.85) * on - win;
		lit_p = 0.45;
	} else if (style == 5.0) {
		float louver = band(f.x, 0.3, 0.7) * band(f.y, 0.5, 0.8) * step(0.75, hw);
		slab = louver * step(0.5, fract(fuv.y * 6.0));
	} else if (style == 6.0) {
		// 招牌：亮色底 + 一行行像字一样的小块
		vec2 g = vec2(fuv.x / 0.55, fuv.y / 0.75);
		float glyph = step(0.35, hash12(floor(g) + seed)) * band(fract(g.x), 0.12, 0.88) * band(fract(g.y), 0.14, 0.86);
		float hue = hash12(vec2(seed, 11.0));
		vec3 bg = 0.55 + 0.45 * cos(6.2831 * (hue + vec3(0.0, 0.33, 0.67)));
		vec3 c = mix(bg, vec3(0.97), glyph);
		alb = c * 0.8;
		rough = 0.4;
		emis = c * night * (2.4 + 1.2 * hash12(vec2(seed, 2.0)));
		return;
	}

	// 首层商铺：大玻璃 + 门头
	float shop_lit = 0.0;
	if (shop && ground_floor) {
		win = band(f.x, 0.04, 0.96) * band(f.y, 0.05, 0.7);
		frame = band(f.y, 0.74, 0.97);
		slab = 0.0;
		rail = 0.0;
		shop_lit = 1.0;
	}
	if (parapet) {
		win = 0.0;
		frame = 0.0;
		rail = 0.0;
		slab = band(fuv.y, top - 0.12, top + 1.0);
	}

	// 墙面：轻微色差 + 雨水污渍 + 楼层线
	float n1 = fbm(fuv * 0.08 + seed);
	// 夜里墙面压暗一点，让亮着的窗更跳
	vec3 c = wall * (0.92 + 0.16 * n1) * mix(1.0, 0.55, night);
	float streak = smoothstep(0.62, 0.95, vnoise(vec2(fuv.x * 1.3, fuv.y * 0.06 + seed)));
	c *= 1.0 - 0.12 * streak;
	if (style != 3.0 && style != 5.0) {
		c *= 1.0 - 0.06 * band(f.y, 0.0, 0.04);
	}

	// 玻璃：白天反射天空，有的拉着窗帘
	vec3 gl = glass_tint(style == 3.0 ? tint : 0.25);
	gl *= 0.85 + 0.3 * hash12(id * 1.37 + seed);
	vec3 curtain_c = mix(vec3(0.78, 0.74, 0.66), vec3(0.6, 0.66, 0.72), step(0.5, hf));
	vec3 glass_c = mix(gl, curtain_c * 0.55, curtain * (style == 3.0 ? 0.0 : 1.0));

	vec3 frame_c = vec3(0.78, 0.79, 0.8);
	vec3 slab_c = mix(wall, vec3(0.82), 0.4) * 1.03;
	vec3 rail_c = mix(wall * 0.95, vec3(0.62, 0.68, 0.72), step(0.5, hash12(vec2(seed, 9.0))) * 0.6);

	// 远处窗格太小就渐变成平均色，避免闪烁
	float px = max(length(fwidth(cell)), 1e-4);
	float lod = smoothstep(0.2, 0.55, px);
	float win_avg = (style == 3.0) ? 0.9 : (style == 2.0 ? 0.5 : (style == 1.0 ? 0.4 : 0.28));
	if (style == 5.0) win_avg = 0.0;
	if (parapet) win_avg = 0.0;

	vec3 albedo = c;
	albedo = mix(albedo, frame_c, clamp(frame, 0.0, 1.0));
	albedo = mix(albedo, slab_c, clamp(slab, 0.0, 1.0));
	albedo = mix(albedo, rail_c, clamp(rail, 0.0, 1.0));
	albedo = mix(albedo, glass_c, win);
	vec3 albedo_far = mix(c, gl * 1.1, win_avg);
	alb = mix(albedo, albedo_far, lod);
	float g = mix(win, win_avg, lod);
	rough = mix(0.86, 0.06 + 0.08 * hw, g);
	metal = 0.0;
	spec = mix(0.3, style == 3.0 ? 1.0 : 0.75, g);

	// 夜里亮灯：同一栋楼按随机顺序一盏盏亮起来；办公楼常常整层亮
	float order = hw;
	if (style == 2.0 || style == 3.0) {
		order = mix(hw, hf, 0.75);
	}
	float ramp = night * sqrt(night);
	float on = step(order, lit_p * ramp) * step(0.02, night);
	on = max(on, shop_lit * step(0.3, hash12(id + seed * 1.9)));
	vec3 lc = lit_color(hash12(id * 2.3 + seed * 0.7), style);
	// 窗里的层次：天花板灯更亮、下半截有家具的暗影
	float inner = 0.75 + 0.35 * smoothstep(0.3, 0.95, f.y) - 0.25 * step(f.y, 0.5) * step(0.5, hash12(id + 4.0));
	float strength = (style == 3.0 || style == 2.0) ? 1.7 : 2.4;
	if (shop_lit > 0.5) strength = 3.4;
	vec3 e_near = lc * win * on * inner * strength * (1.0 - curtain * 0.35);
	// 远处：把好几扇窗并成一格随机亮灭（格子大约一个像素），平均亮度不变但保留点点灯光的感觉
	float lvl = clamp(ceil(log2(px / 1.2)), 0.0, 6.0);
	vec2 cid = floor(cell / exp2(lvl));
	float on_far = step(hash12(cid + vec2(seed * 3.1 + lvl * 17.0, lvl)), lit_p * ramp) * step(0.02, night);
	vec3 e_far = lit_color(hash12(cid + seed), style) * win_avg * on_far * strength * 0.9;
	emis = mix(e_near, e_far, lod) * night;
}

void fragment() {
	vec3 alb = vec3(0.5);
	float rough = 0.9;
	float metal = 0.0;
	float spec = 0.3;
	vec3 emis = vec3(0.0);
	shade(use_uv ? uv_wall : COLOR, wpos, v_scale, v_par, v_onrm, v_opos, v_fuv, v_facew, alb, rough, metal, spec, emis);
	if (roof_mesh) {
		// 坡屋顶被非等比缩放过，插值法线不准，直接用屏幕导数算平面法线
		vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
		NORMAL = dot(n, -VERTEX) < 0.0 ? -n : n;
	}
	ALBEDO = alb;
	ROUGHNESS = rough;
	METALLIC = metal;
	SPECULAR = spec;
	EMISSION = emis;
}
