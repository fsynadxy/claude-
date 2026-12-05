// 暗角
shader_type canvas_item;

uniform float strength = 0.38;

void fragment() {
	vec2 uv = (UV - 0.5) * vec2(1.0, 0.82);
	float v = smoothstep(0.32, 0.78, length(uv));
	COLOR = vec4(0.0, 0.0, 0.0, v * strength);
}
