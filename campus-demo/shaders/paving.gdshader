// 铺装：错缝石板，每块砖随机色差，砖缝更暗更粗糙
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 color_a : source_color = vec3(0.64, 0.62, 0.58);
uniform vec3 color_b : source_color = vec3(0.70, 0.66, 0.61);
uniform vec3 grout_color : source_color = vec3(0.42, 0.41, 0.39);
uniform vec2 tile_size = vec2(0.6, 0.3);
uniform float grout_width = 0.012;
uniform float roughness_value = 0.78;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz / tile_size;
	float row = floor(p.y);
	p.x += mod(row, 2.0) * 0.5;
	vec2 id = floor(p);
	vec2 f = fract(p);
	vec2 dist = min(f, 1.0 - f) * tile_size;
	float e = min(dist.x, dist.y);
	float fw = fwidth(e) + 0.0001;
	float grout = 1.0 - smoothstep(grout_width - fw, grout_width + fw, e);
	vec3 tile = mix(color_a, color_b, hash12(id));
	tile *= 0.9 + 0.18 * hash12(id + 7.31);
	float n = fbm(wpos.xz * 1.7);
	tile *= 0.92 + 0.16 * n;
	vec3 c = mix(tile, grout_color, grout);
	ALBEDO = c * COLOR.rgb;
	ROUGHNESS = mix(roughness_value - 0.08 * n, 0.95, grout);
	AO = 1.0 - grout * 0.5;
	SPECULAR = 0.4;
}
