// 铁丝网 / 栏杆：一张薄片 + alpha scissor 画出菱形网格或竖条，能投出网格影子。
// pattern = 0 菱形铁丝网；pattern = 1 竖向栏杆
shader_type spatial;
render_mode cull_disabled;

uniform vec3 color : source_color = vec3(0.24, 0.42, 0.33);
uniform float cell = 0.07;
uniform float wire = 0.0045;
uniform int pattern = 0;
uniform float metallic_value = 0.4;

void fragment() {
	vec2 uv = UV / cell;
	float edge;
	if (pattern == 0) {
		vec2 d = vec2(uv.x + uv.y, uv.x - uv.y) * 0.7071;
		vec2 f = abs(fract(d) - 0.5);
		edge = 0.5 - max(f.x, f.y);
	} else {
		float fx = abs(fract(uv.x) - 0.5);
		edge = 0.5 - fx;
	}
	float w = wire / cell;
	float fw = fwidth(edge) + 0.0001;
	// 远处线宽不小于约一个像素，避免整片网消失 / 闪烁
	w = max(w, fw * 0.7);
	float mask = 1.0 - smoothstep(w - fw * 0.5, w + fw * 0.5, edge);
	ALPHA = mask;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ALBEDO = color;
	METALLIC = metallic_value;
	ROUGHNESS = 0.5;
}
