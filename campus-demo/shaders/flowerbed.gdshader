// 花坛里的开花小灌木：交叉面片 + 程序化叶丛轮廓，随机点缀花朵。
// 顶点色：rgb = 这一丛的花色，a = 随机值
shader_type spatial;
render_mode cull_disabled;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 leaf_a : source_color = vec3(0.4, 0.6, 0.27);
uniform vec3 leaf_b : source_color = vec3(0.17, 0.32, 0.14);
uniform float flower_amount = 0.3;

varying float rnd;
varying vec3 fcol;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float sway = (1.0 - UV.y) * 0.02;
	VERTEX.x += sin(TIME * 2.3 + wp.x * 1.7 + wp.z * 1.1) * sway;
	VERTEX.z += sin(TIME * 1.9 + wp.z * 1.3) * sway;
	fcol = COLOR.rgb;
	rnd = COLOR.a;
}

void fragment() {
	vec2 uv = UV * 2.0 - 1.0;
	uv.y = uv.y * 1.15 + 0.1;
	float r = length(uv);
	float n = vnoise(UV * 5.0 + rnd * 13.0);
	float blob = 1.0 - smoothstep(0.55, 0.95, r + (n - 0.5) * 0.8);
	float holes = vnoise(UV * 17.0 + rnd * 29.0);
	float mask = blob * smoothstep(0.28, 0.38, holes + 0.25 * (1.0 - r));
	ALPHA = mask;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	float fl = smoothstep(1.0 - flower_amount, 1.04 - flower_amount, vnoise(UV * 19.0 + rnd * 7.0 + 3.0));
	vec3 leaf = mix(leaf_b, leaf_a, vnoise(UV * 9.0 + rnd * 4.0));
	leaf *= mix(1.0, 0.55, UV.y);
	vec3 c = mix(leaf, fcol, fl * (1.0 - UV.y * 0.4));
	ALBEDO = c;
	BACKLIGHT = c * 0.3;
	ROUGHNESS = 0.8;
	SPECULAR = 0.2;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
