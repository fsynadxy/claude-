// 城市灯点（MultiMesh 面片，始终朝向镜头）：路灯灯头、楼顶红色航空障碍灯
// 实例颜色 = 灯光颜色（rgb）与亮度（a）
// INSTANCE_CUSTOM.x  近处的大小（米）；.y 类型（0 常亮，1 闪烁）；.z 闪烁相位
// 远处会保持至少两三个像素大，所以几公里外的灯也能看见；只在夜里亮（night）。
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform float night = 0.0;
uniform float min_pixel_angle = 0.0021;

varying vec4 v_col;
varying float v_fade;

void vertex() {
	vec3 c = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float dist = length(c - CAMERA_POSITION_WORLD);
	float size = max(INSTANCE_CUSTOM.x, dist * min_pixel_angle);
	vec4 vc = VIEW_MATRIX * vec4(c, 1.0);
	vc.xy += VERTEX.xy * size;
	POSITION = PROJECTION_MATRIX * vc;
	float blink = 1.0;
	if (INSTANCE_CUSTOM.y > 0.5) {
		float ph = fract(TIME * 0.55 + INSTANCE_CUSTOM.z);
		blink = smoothstep(0.0, 0.08, ph) * (1.0 - smoothstep(0.35, 0.6, ph));
	}
	// 远处稍微暗一点（大气），但不要完全消失
	v_fade = mix(1.0, 0.35, smoothstep(300.0, 6000.0, dist));
	v_col = COLOR * blink;
}

void fragment() {
	float r = length(UV * 2.0 - 1.0);
	float core = exp(-r * r * 9.0);
	float halo = exp(-r * r * 2.2) * 0.25;
	float a = (core + halo) * smoothstep(1.0, 0.85, r);
	ALBEDO = v_col.rgb * v_col.a * a * night * v_fade;
}
