// 树冠面片：程序化的“花簇”轮廓 + 镂空小洞，alpha scissor 能投出斑驳树影。
// 顶点色：r = 随机值，g = 在树冠里的外侧程度（内侧更暗），b = 受风影响程度
shader_type spatial;
render_mode cull_disabled;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 color_a : source_color = vec3(1.0, 0.84, 0.89);
uniform vec3 color_b : source_color = vec3(0.96, 0.66, 0.77);
uniform vec3 color_dark : source_color = vec3(0.6, 0.36, 0.46);
uniform float puff_cells = 5.0;      // 每张面片上大约有几×几个小花团
uniform float puff_size = 0.42;      // 花团半径（相对格子）
uniform float wind_strength = 0.05;
uniform float backlight_amount = 0.55;

varying float rnd;
varying float ao;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float w = sin(TIME * 1.3 + wp.x * 0.25 + wp.z * 0.2) * 0.6
			+ sin(TIME * 2.9 + wp.y * 0.9 + wp.x * 0.5) * 0.4;
	VERTEX += vec3(1.0, 0.2, 0.55) * w * wind_strength * COLOR.b;
	rnd = COLOR.r;
	ao = COLOR.g;
}

// 一张面片上撒一堆随机大小的圆形“小花团”（Worley 思路），比一整块剪影更像樱花
float puffs(vec2 uv, float seed, out float shade) {
	vec2 g = uv * puff_cells;
	vec2 i = floor(g);
	vec2 f = fract(g);
	float m = 0.0;
	shade = 0.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 o = vec2(float(x), float(y));
			vec2 id = i + o + seed;
			vec2 h = vec2(hash12(id), hash12(id + 17.0));
			float rr = puff_size * (0.65 + 0.6 * hash12(id + 5.0));
			float d = length(o + h - f);
			float v = 1.0 - smoothstep(rr - 0.07, rr, d);
			if (v > m) {
				m = v;
				shade = hash12(id + 9.0) * 0.6 + (1.0 - d / max(rr, 0.01)) * 0.4;
			}
		}
	}
	return m;
}

void fragment() {
	vec2 uv = UV * 2.0 - 1.0;
	float r = length(uv);
	float n = vnoise(UV * 4.5 + rnd * 17.0);
	float blob = 1.0 - smoothstep(0.55, 1.0, r + (n - 0.5) * 0.6);
	float shade;
	float mask = blob * puffs(UV, floor(rnd * 97.0), shade);
	ALPHA = mask;
	ALPHA_SCISSOR_THRESHOLD = 0.5;

	float cv = vnoise(UV * 8.0 + rnd * 5.0);
	vec3 c = mix(color_a, color_b, cv * 0.6 + (1.0 - shade) * 0.4);
	c = mix(color_dark, c, mix(0.5, 1.0, ao));
	c *= 0.9 + 0.2 * rnd;
	ALBEDO = c;
	BACKLIGHT = c * backlight_amount;
	ROUGHNESS = 0.85;
	SPECULAR = 0.15;
	// 双面渲染时引擎会把背面法线翻过来；这里翻回去，保持“球形”树冠法线
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
