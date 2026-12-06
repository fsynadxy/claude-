// Soft warm vignette, the classic HD-2D frame darkening.
shader_type canvas_item;

uniform float strength = 0.55;
uniform float inner = 0.42;
uniform vec4 tint : source_color = vec4(0.16, 0.07, 0.05, 1.0);

void fragment() {
	vec2 uv = SCREEN_UV - 0.5;
	uv.x *= SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x * 0.75;
	float d = length(uv);
	float v = smoothstep(inner, 0.95, d) * strength;
	COLOR = vec4(tint.rgb, v);
}
