// 城市地面：按规则路网直接在着色器里画出马路、人行道、斑马线、车道线、街区地面。
// 街区内部：近处是水泥地 / 停车场 / 公园；远处画成一片片低矮民居的屋顶（不用真的建几万栋小房子）。
// 夜里：路灯在地上照出一圈圈光，远处马路上有车灯拉出的光带，民居屋顶间透出零星灯光。
// 路网参数要和 scripts/build/city.gd 保持一致。
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform float night = 0.0;
uniform vec2 origin = vec2(-179.0, 46.0);
uniform vec2 pitch = vec2(104.0, 78.0);
uniform float local_half = 7.0;
uniform float art_half = 13.0;
uniform float local_walk = 3.0;
uniform float art_walk = 4.0;
uniform vec2 center = vec2(-75.0, -32.0);
// 这个半径以内街区里是真实建模的楼，地面画水泥地；以外画民居屋顶
uniform float detail_radius = 760.0;
// 这个半径以外，马路上画流动的车灯（以内有真实的 3D 小车）
uniform float traffic_radius = 1380.0;
uniform float lamp_spacing = 32.0;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float aaband(float x, float lo, float hi) {
	float w = max(fwidth(x), 1e-4);
	return clamp((x - lo) / w + 0.5, 0.0, 1.0) * clamp((hi - x) / w + 0.5, 0.0, 1.0);
}

// 一个方向的车流：返回车灯亮度。t 沿路方向坐标，lane 车道编号，dir 行驶方向
float traffic(float t, float lane, float dir, float road_id) {
	float sp = 11.0 + 4.0 * hash12(vec2(lane, road_id));
	float u = t - dir * TIME * sp;
	float cell = floor(u / 26.0);
	float k = fract(u / 26.0);
	float present = step(0.45, hash12(vec2(cell, lane + road_id * 7.0)));
	return present * aaband(k, 0.4, 0.57);
}

void fragment() {
	vec2 p = wpos.xz;
	float ix = floor((p.x - origin.x) / pitch.x + 0.5);
	float jz = floor((p.y - origin.y) / pitch.y + 0.5);
	float dx = p.x - (origin.x + ix * pitch.x);
	float dz = p.y - (origin.y + jz * pitch.y);
	bool ax = mod(ix, 4.0) < 0.5;
	bool az = abs(mod(jz, 4.0) - 2.0) < 0.5;
	float hx = ax ? art_half : local_half;
	float hz = az ? art_half : local_half;
	float wx = ax ? art_walk : local_walk;
	float wz = az ? art_walk : local_walk;
	float adx = abs(dx);
	float adz = abs(dz);
	float ax_in = hx - wx;   // 南北向马路沥青半宽
	float az_in = hz - wz;   // 东西向
	float dist_c = length(p - center);

	float on_x = aaband(adx, -1.0, ax_in);
	float on_z = aaband(adz, -1.0, az_in);
	float asphalt = max(on_x, on_z);
	float walk = max(aaband(adx, -1.0, hx), aaband(adz, -1.0, hz)) * (1.0 - asphalt);
	float block = 1.0 - asphalt - walk;

	vec3 col;
	float rough = 0.9;
	vec3 emis = vec3(0.0);

	// —— 沥青 ——
	float an = fbm(p * 0.21);
	vec3 asp = vec3(0.27, 0.28, 0.3) * (0.85 + 0.3 * an) + 0.03 * vnoise(p * 3.0);
	float paint = 0.0;
	// 南北向马路的标线（不在路口里）
	float mid_x = 1.0 - on_z;
	float mid_z = 1.0 - on_x;
	if (ax) {
		paint += aaband(adx, 0.0, 0.12) * mid_x;
		paint += aaband(abs(adx - 4.5), 0.0, 0.08) * step(0.5, fract(p.y / 8.0)) * mid_x;
	} else {
		paint += aaband(adx, 0.0, 0.07) * step(0.5, fract(p.y / 6.0)) * mid_x;
	}
	if (az) {
		paint += aaband(adz, 0.0, 0.12) * mid_z;
		paint += aaband(abs(adz - 4.5), 0.0, 0.08) * step(0.5, fract(p.x / 8.0)) * mid_z;
	} else {
		paint += aaband(adz, 0.0, 0.07) * step(0.5, fract(p.x / 6.0)) * mid_z;
	}
	// 斑马线：路口四边、对着人行道的位置
	float zebra_x = on_x * aaband(adz, az_in + 0.6, hz - 0.4) * step(0.5, fract(dx / 0.9));
	float zebra_z = on_z * aaband(adx, ax_in + 0.6, hx - 0.4) * step(0.5, fract(dz / 0.9));
	paint += (zebra_x + zebra_z) * (1.0 - on_x * on_z);
	paint = clamp(paint, 0.0, 1.0);
	asp = mix(asp, vec3(0.86, 0.86, 0.82), paint * 0.9);

	// —— 人行道 ——
	vec2 tile = fract(p / 0.6);
	float grout = 1.0 - aaband(tile.x, 0.04, 0.96) * aaband(tile.y, 0.04, 0.96);
	vec3 sw = vec3(0.6, 0.59, 0.57) * (0.92 + 0.12 * vnoise(p * 1.3)) * (1.0 - 0.15 * grout);
	float curb = max(aaband(adx, ax_in, ax_in + 0.22) * (1.0 - on_z), aaband(adz, az_in, az_in + 0.22) * (1.0 - on_x));
	sw = mix(sw, vec3(0.74, 0.73, 0.7), curb);

	// —— 街区 ——
	vec2 bid = vec2(floor((p.x - origin.x) / pitch.x), floor((p.y - origin.y) / pitch.y));
	float bh = hash12(bid + 17.0);
	vec3 blk;
	float blk_rough = 0.92;
	vec3 blk_emis = vec3(0.0);
	float far_mix = smoothstep(detail_radius - 60.0, detail_radius + 60.0, dist_c);
	// 近处：水泥地 / 停车场 / 草地
	vec3 conc = vec3(0.5, 0.5, 0.48) * (0.85 + 0.25 * fbm(p * 0.12));
	vec2 lot = fract(p / vec2(2.5, 5.5));
	float stall = (1.0 - aaband(lot.x, 0.04, 0.96)) * step(0.55, bh) * step(bh, 0.62);
	conc = mix(conc, vec3(0.83), stall * 0.7);
	vec3 near_blk = conc;
	if (bh < 0.07) {
		near_blk = vec3(0.3, 0.42, 0.2) * (0.8 + 0.3 * fbm(p * 0.3));
	}
	// 远处：一格格民居屋顶，中间是窄巷
	vec2 rc = p / vec2(9.0, 11.0);
	vec2 rid = floor(rc);
	vec2 rf = fract(rc);
	float rh = hash12(rid + bid * 3.1);
	float roof = aaband(rf.x, 0.1, 0.9) * aaband(rf.y, 0.08, 0.92) * step(0.12, rh);
	vec3 roof_c = vec3(0.42, 0.43, 0.45);
	if (rh > 0.75) roof_c = vec3(0.3, 0.34, 0.42);
	else if (rh > 0.6) roof_c = vec3(0.45, 0.36, 0.3);
	else if (rh > 0.45) roof_c = vec3(0.62, 0.62, 0.6);
	else if (rh > 0.3) roof_c = vec3(0.34, 0.36, 0.34);
	roof_c *= 0.85 + 0.3 * vnoise(p * 0.7);
	vec3 far_blk = mix(vec3(0.2, 0.2, 0.21), roof_c, roof);
	if (bh < 0.07) {
		far_blk = vec3(0.24, 0.34, 0.17) * (0.8 + 0.3 * fbm(p * 0.15));
	}
	float window_glow = roof * step(0.82, hash12(rid * 1.7 + bid)) * (0.6 + 0.4 * hash12(rid));
	blk = mix(near_blk, far_blk, far_mix);
	blk_emis = vec3(1.0, 0.75, 0.45) * window_glow * far_mix * night * 1.4;

	col = asp * asphalt + sw * walk + blk * block;
	rough = mix(0.92, 0.85, asphalt);
	emis = blk_emis * block;

	// —— 夜间：路灯光圈 ——
	if (night > 0.01) {
		float lx = adx - (hx - 0.8);
		float lz = adz - (hz - 0.8);
		float tz = p.y - (floor(p.y / lamp_spacing) + 0.5) * lamp_spacing;
		float tx = p.x - (floor(p.x / lamp_spacing) + 0.5) * lamp_spacing;
		float pool = exp(-(lx * lx + tz * tz) / 26.0) * step(adz, hz + 30.0);
		pool = max(pool, exp(-(lz * lz + tx * tx) / 26.0));
		vec3 lamp_c = mix(vec3(1.0, 0.78, 0.5), vec3(0.86, 0.92, 1.0), step(0.5, hash12(vec2(ix, jz))));
		emis += lamp_c * pool * (asphalt + walk) * 0.55 * night;
		// 远处的车流光带：靠左行驶，白色车头灯迎面、红色尾灯远去
		float far_traffic = smoothstep(traffic_radius - 40.0, traffic_radius + 80.0, dist_c);
		if (far_traffic > 0.0) {
			float lanes_x = ax ? 2.0 : 1.0;
			float lanes_z = az ? 2.0 : 1.0;
			float tr = 0.0;
			float tw = 0.0;
			// 南北向
			float lane_x = clamp(floor(adx / 4.5), 0.0, lanes_x - 1.0);
			float lane_cx = (lane_x + 0.5) * (ax ? 4.5 : 3.5);
			float in_lane_x = aaband(abs(adx - lane_cx), 0.0, 0.9) * on_x * (1.0 - on_z);
			float dir_x = sign(dx);
			float car_x = traffic(p.y, lane_x + dir_x * 3.0, dir_x, ix) * in_lane_x;
			// 东西向
			float lane_z = clamp(floor(adz / 4.5), 0.0, lanes_z - 1.0);
			float lane_cz = (lane_z + 0.5) * (az ? 4.5 : 3.5);
			float in_lane_z = aaband(abs(adz - lane_cz), 0.0, 0.9) * on_z * (1.0 - on_x);
			float dir_z = sign(dz);
			float car_z = traffic(p.x, lane_z + dir_z * 3.0 + 50.0, -dir_z, jz) * in_lane_z;
			vec3 head = vec3(1.0, 0.93, 0.8) * 5.0;
			vec3 tail = vec3(1.0, 0.12, 0.08) * 3.5;
			emis += (car_x * (dir_x > 0.0 ? head : tail) + car_z * (dir_z > 0.0 ? head : tail)) * far_traffic * night;
		}
	}

	ALBEDO = col;
	ROUGHNESS = rough;
	SPECULAR = 0.35;
	EMISSION = emis;
}
