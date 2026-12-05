// 校旗：顶点波动模拟布料飘动，中间一个星形校徽
shader_type spatial;
render_mode cull_disabled;

uniform vec3 base_color : source_color = vec3(0.13, 0.2, 0.42);
uniform vec3 emblem_color : source_color = vec3(0.96, 0.94, 0.86);

void vertex() {
	float k = UV.x;
	VERTEX.z += sin(TIME * 4.2 - UV.x * 6.5) * 0.16 * k;
	VERTEX.y += sin(TIME * 3.1 - UV.x * 4.0) * 0.04 * k;
	VERTEX.x -= abs(sin(TIME * 2.0 - UV.x * 3.0)) * 0.05 * k;
}

void fragment() {
	vec2 p = (UV - vec2(0.5)) * vec2(1.5, 1.0);
	float r = length(p);
	float a = atan(p.y, p.x);
	float star_r = 0.17 + 0.09 * cos(a * 5.0 + 1.5708);
	float star = 1.0 - smoothstep(star_r - 0.01, star_r + 0.01, r);
	float ring = smoothstep(0.012, 0.0, abs(r - 0.3));
	float shade = 0.85 + 0.15 * sin(UV.x * 6.5 - TIME * 4.2);
	ALBEDO = mix(base_color, emblem_color, max(star, ring)) * shade;
	ROUGHNESS = 0.8;
	BACKLIGHT = vec3(0.25);
}
