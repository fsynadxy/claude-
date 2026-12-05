// 泳池水面：噪声做波纹法线，假的池底（泳道线 + 焦散），菲涅尔加深 + 天空反射
shader_type spatial;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 shallow : source_color = vec3(0.47, 0.83, 0.87);
uniform vec3 deep : source_color = vec3(0.08, 0.42, 0.58);
uniform vec3 lane_color : source_color = vec3(0.1, 0.22, 0.52);
uniform float lane_width = 2.0;
uniform float ripple = 0.09;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float waves(vec2 p, float t) {
	return vnoise(p * 1.7 + vec2(t, t * 0.7)) + 0.5 * vnoise(p * 4.1 - vec2(t * 1.3, t));
}

void fragment() {
	vec2 p = wpos.xz;
	float t = TIME * 0.6;
	float e = 0.05;
	float h0 = waves(p, t);
	float hx = waves(p + vec2(e, 0.0), t);
	float hz = waves(p + vec2(0.0, e), t);
	vec3 n = normalize(vec3((h0 - hx) / e * ripple, 1.0, (h0 - hz) / e * ripple));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);

	float lane = abs(fract(wpos.z / lane_width) - 0.5);
	float stripe = 1.0 - smoothstep(0.04, 0.07, lane);
	float caust = pow(1.0 - abs(vnoise(p * 2.3 + t) - vnoise(p * 2.9 - t * 1.2)), 10.0);
	vec3 bottom = mix(shallow, lane_color, stripe * 0.65) + caust * 0.22;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALBEDO = mix(bottom, deep, 0.3 + fres * 0.45);
	ROUGHNESS = 0.03;
	SPECULAR = 0.6;
}
