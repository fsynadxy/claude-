// 天空：渐变 + 太阳/月亮光晕 + 程序化云 + 星星。参数由 day_night.gd 按时间驱动。
shader_type sky;

#include "res://shaders/noise.gdshaderinc"

uniform vec3 top_color : source_color = vec3(0.3, 0.5, 0.85);
uniform vec3 horizon_color : source_color = vec3(0.8, 0.86, 0.93);
uniform vec3 ground_color : source_color = vec3(0.3, 0.31, 0.33);
uniform vec3 glow_color : source_color = vec3(1.0, 0.85, 0.65);
uniform float glow_strength = 0.6;
uniform float horizon_sharpness = 3.5;
uniform float disk_angle = 0.8;
uniform float disk_strength = 25.0;
uniform vec3 disk_color : source_color = vec3(1.0, 0.95, 0.85);
uniform float star_strength = 0.0;
uniform float cloud_coverage = 0.45;
uniform vec3 cloud_light : source_color = vec3(1.0);
uniform vec3 cloud_dark : source_color = vec3(0.72, 0.75, 0.82);
uniform float cloud_offset = 0.0;
uniform float sky_energy = 1.0;

void sky() {
	vec3 d = normalize(EYEDIR);
	float h = d.y;
	float hz = pow(1.0 - clamp(h, 0.0, 1.0), horizon_sharpness);
	vec3 col = mix(top_color, horizon_color, hz);
	if (h < 0.0) {
		col = mix(horizon_color, ground_color, smoothstep(0.0, 0.12, -h));
	}

	float cloud = 0.0;
	if (h > 0.0) {
		vec2 cp = d.xz / (h + 0.12) * 0.9 + vec2(cloud_offset, cloud_offset * 0.37);
		float n1 = fbm(cp * 0.55);
		float n2 = fbm(cp * 1.9 + vec2(3.1, 7.7));
		float base = n1 * 0.8 + n2 * 0.35;
		cloud = smoothstep(1.0 - cloud_coverage, 1.25 - cloud_coverage, base);
		cloud *= smoothstep(0.0, 0.18, h);
		vec3 cc = mix(cloud_light, cloud_dark, smoothstep(0.35, 0.9, n2));
		col = mix(col, cc, cloud * 0.9);
	}

	if (LIGHT0_ENABLED) {
		float c = max(dot(d, LIGHT0_DIRECTION), 0.0);
		float g = pow(c, 6.0) * 0.45 + pow(c, 48.0) * 0.55;
		col += glow_color * g * glow_strength * (0.35 + 0.65 * hz) * (1.0 - cloud * 0.4);
		float cosd = cos(radians(disk_angle * 0.5));
		float disk = smoothstep(cosd - 0.00003, cosd + 0.00001, c);
		col += disk_color * disk * disk_strength * step(0.0, h) * (1.0 - cloud * 0.85);
	}

	if (star_strength > 0.0 && h > 0.0) {
		vec3 sp = d * 230.0;
		vec3 cell = floor(sp);
		float r = hash13(cell);
		float s = step(0.9975, r) * smoothstep(0.45, 0.0, length(fract(sp) - 0.5));
		col += vec3(s) * star_strength * (0.4 + 0.6 * hash13(cell + 3.0)) * smoothstep(0.02, 0.25, h) * (1.0 - cloud);
	}

	COLOR = col * sky_energy;
}
