// 远景城市楼块：程序化窗格，夜里随机亮灯
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 wall : source_color = vec3(0.7, 0.71, 0.73);
uniform float night = 0.0;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 uv = tri_uv(wpos, wnrm);
	vec2 cs = vec2(2.6, 3.1);
	vec2 id = floor(uv / cs);
	vec2 f = fract(uv / cs);
	float side = 1.0 - step(0.5, abs(wnrm.y));
	float win = step(0.22, f.x) * step(f.x, 0.78) * step(0.3, f.y) * step(f.y, 0.82) * side;
	float lit = step(0.58, hash12(id + floor(wpos.xz * 0.02) * 13.7));
	vec3 c = wall * COLOR.rgb * (0.9 + 0.1 * hash12(id * 1.7));
	ALBEDO = mix(c, vec3(0.12, 0.14, 0.17), win * 0.75);
	EMISSION = win * lit * night * vec3(1.0, 0.82, 0.55) * 2.2;
	ROUGHNESS = mix(0.9, 0.2, win);
}
