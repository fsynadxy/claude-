// 外墙涂料 / 混凝土：世界坐标噪声做色差，底部和窗下有一点雨水污渍
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 albedo : source_color = vec3(0.9, 0.86, 0.78);
uniform float variation = 0.05;
uniform float grime = 0.35;
uniform float roughness_value = 0.88;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 uv = tri_uv(wpos, wnrm);
	float n1 = fbm(uv * 0.55);
	float n2 = vnoise(uv * 7.0);
	vec3 c = albedo * COLOR.rgb;
	c *= 1.0 + (n1 - 0.5) * variation * 2.0 + (n2 - 0.5) * 0.035;
	float vertical = 1.0 - abs(wnrm.y);
	float streak = smoothstep(0.6, 0.95, vnoise(vec2(uv.x * 3.0, wpos.y * 0.22 + n1 * 0.8))) * vertical;
	float ground = smoothstep(1.1, 0.0, wpos.y) * vertical;
	c *= 1.0 - grime * (0.45 * ground + 0.2 * streak);
	ALBEDO = c;
	ROUGHNESS = roughness_value;
	SPECULAR = 0.3;
}
