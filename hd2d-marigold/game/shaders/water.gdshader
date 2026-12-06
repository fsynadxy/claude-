// Pixel-art water for HD-2D: everything is snapped to the 32 texel/metre grid
// of the rest of the world so ripples, sparkles and the shore foam read as pixels.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, specular_schlick_ggx;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;

uniform vec3 shallow_color : source_color = vec3(0.24, 0.62, 0.60);
uniform vec3 deep_color : source_color = vec3(0.07, 0.30, 0.38);
uniform vec3 sky_tint : source_color = vec3(1.0, 0.70, 0.46);
uniform vec3 foam_color : source_color = vec3(0.96, 0.92, 0.84);
uniform float texels_per_meter = 32.0;
uniform vec2 flow = vec2(0.35, 0.0);
uniform float depth_scale = 0.55;
uniform float foam_width = 0.16;
uniform float refraction = 0.012;

varying vec3 world_pos;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
	           mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = floor(world_pos.xz * texels_per_meter) / texels_per_meter;
	float t = TIME;

	// thickness of water in front of the terrain (for colour + foam)
	float d = texture(depth_tex, SCREEN_UV).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec3 ndc = vec3(SCREEN_UV, d) * 2.0 - 1.0;
#else
	vec3 ndc = vec3(SCREEN_UV * 2.0 - 1.0, d);
#endif
	vec4 view = INV_PROJECTION_MATRIX * vec4(ndc, 1.0);
	view.xyz /= view.w;
	float thickness = max(0.0, -view.z + VERTEX.z);

	float ripple = vnoise(p * 2.2 + flow * t) * 0.6 + vnoise(p * 4.5 - flow * t * 1.3 + 7.0) * 0.4;
	float band = step(0.62, ripple);                       // light ripple bands
	float sparkle = step(0.93, vnoise(p * 9.0 + vec2(t * 0.9, -t * 0.4))) * step(0.62, vnoise(p * 2.0 + t * 0.2));

	float depth_t = clamp(thickness / depth_scale, 0.0, 1.0);
	depth_t = floor(depth_t * 4.0) / 4.0;                   // stepped, pixel-art style
	vec3 col = mix(shallow_color, deep_color, depth_t);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	col = mix(col, sky_tint, 0.12 * fres);
	col += band * 0.07 * vec3(1.0, 0.92, 0.75);
	col += sparkle * vec3(1.0, 0.92, 0.75) * 0.9;

	float foam_n = vnoise(p * 6.0 + vec2(t * 0.6, 0.0));
	float foam = step(thickness, foam_width * (0.55 + 0.9 * foam_n));

	vec2 offs = vec2(ripple - 0.5) * refraction;
	vec3 under = textureLod(screen_tex, SCREEN_UV + offs, 0.0).rgb;
	float alpha = mix(0.72, 0.94, depth_t);
	col = mix(under, col, alpha);
	col = mix(col, foam_color, foam);

	ALBEDO = col;
	EMISSION = sparkle * vec3(1.0, 0.85, 0.6) * 1.5 + col * 0.12;
	ROUGHNESS = 0.3;
	SPECULAR = 0.35;
	METALLIC = 0.0;
}
