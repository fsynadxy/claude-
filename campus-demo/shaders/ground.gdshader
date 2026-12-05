// 地面：草地 / 操场沙土 / 沥青 / 塑胶跑道 共用，换参数即可
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 color_a : source_color = vec3(0.37, 0.54, 0.23);
uniform vec3 color_b : source_color = vec3(0.31, 0.48, 0.18);
uniform vec3 color_c : source_color = vec3(0.54, 0.6, 0.29);
uniform float scale = 0.25;
uniform float speckle = 0.25;
uniform float roughness_value = 0.95;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz;
	float n1 = fbm(p * scale * 0.15);
	float n2 = fbm(p * scale);
	float n3 = vnoise(p * 9.0);
	vec3 c = mix(color_a, color_b, smoothstep(0.3, 0.7, n2));
	c = mix(c, color_c, smoothstep(0.55, 0.8, n1) * 0.75);
	c *= 1.0 + (n3 - 0.5) * speckle;
	ALBEDO = c * COLOR.rgb;
	ROUGHNESS = roughness_value;
	SPECULAR = 0.3;
}
