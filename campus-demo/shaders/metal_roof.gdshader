// 金属屋面：沿某个世界坐标轴重复的立边咬合缝 + 轻微锈迹
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 color : source_color = vec3(0.34, 0.4, 0.44);
uniform float seam_spacing = 0.55;
uniform bool along_x = false;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float c = along_x ? wpos.x : wpos.z;
	float f = abs(fract(c / seam_spacing) - 0.5);
	float seam = smoothstep(0.44, 0.5, f);
	float shade = 1.0 - 0.12 * smoothstep(0.3, 0.46, f) + 0.25 * seam;
	float n = fbm(wpos.xz * 0.35 + wpos.y * 0.2);
	vec3 col = color * shade * (0.9 + 0.2 * n);
	ALBEDO = col;
	METALLIC = 0.55;
	ROUGHNESS = 0.42 + 0.2 * n;
}
