// 钟面：用 UV 极坐标画刻度，圆外镂空；夜里表盘会亮
shader_type spatial;

uniform float night = 0.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x);
	float hour_d = abs(fract(a / TAU * 12.0 + 0.5) - 0.5) * TAU / 12.0 * r;
	float min_d = abs(fract(a / TAU * 60.0 + 0.5) - 0.5) * TAU / 60.0 * r;
	float ink = 0.0;
	ink = max(ink, step(hour_d, 0.032) * step(0.7, r) * step(r, 0.88));
	ink = max(ink, step(min_d, 0.011) * step(0.82, r) * step(r, 0.88));
	ink = max(ink, smoothstep(0.92, 0.94, r));
	ink = max(ink, 1.0 - smoothstep(0.04, 0.06, r));
	vec3 face = vec3(0.95, 0.94, 0.9);
	ALBEDO = mix(face, vec3(0.06, 0.07, 0.08), ink);
	EMISSION = face * (1.0 - ink) * night * vec3(1.6, 1.5, 1.25);
	ROUGHNESS = 0.35;
	ALPHA = 1.0 - step(1.0, r);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
}
