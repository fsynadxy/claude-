// 修剪过的绿篱：高频噪声模拟叶片的明暗
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 color_a : source_color = vec3(0.32, 0.5, 0.24);
uniform vec3 color_b : source_color = vec3(0.18, 0.33, 0.15);

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 uv = tri_uv(wpos, wnrm);
	float n = vnoise(uv * 14.0) * 0.6 + vnoise(uv * 33.0) * 0.4;
	float big = fbm(uv * 0.8);
	vec3 c = mix(color_b, color_a, smoothstep(0.25, 0.8, n));
	c *= 0.85 + 0.3 * big;
	ALBEDO = c * COLOR.rgb;
	ROUGHNESS = 0.9;
	SPECULAR = 0.2;
	AO = mix(0.6, 1.0, n);
	BACKLIGHT = c * 0.25;
}
