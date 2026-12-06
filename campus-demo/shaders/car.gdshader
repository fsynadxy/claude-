// 路上跑的小车（MultiMesh）：位置在顶点着色器里按时间沿路平移，不占用 CPU。
// 实例变换把车放在车道起点、车头朝 +X；INSTANCE_CUSTOM.x 车道长度，.y 速度（米/秒），.z 初始相位（0~1）
// 车道两端 8 米内车子会缩小消失（路口尽头不会突然跳出来）。
// 网格 UV.x 标记部件：0 车身  1 车窗  2 车头灯  3 尾灯  4 电车侧窗（夜里亮）  5 电车色带（颜色由 INSTANCE_CUSTOM.w 决定）
shader_type spatial;

uniform float night = 0.0;
// 截图 / 录屏时把车流和电车的时间往后拨（命令行 --traffic=秒）
uniform float time_shift = 0.0;

varying float v_part;
varying float v_hue;

void vertex() {
	float L = max(INSTANCE_CUSTOM.x, 1.0);
	float s = fract(INSTANCE_CUSTOM.z + (TIME + time_shift) * INSTANCE_CUSTOM.y / L) * L;
	float grow = smoothstep(0.0, 8.0, s) * smoothstep(L, L - 8.0, s);
	VERTEX *= grow;
	VERTEX.x += s;
	v_part = UV.x;
	v_hue = INSTANCE_CUSTOM.w;
}

void fragment() {
	vec3 body = COLOR.rgb;
	if (v_part < 0.5) {
		ALBEDO = body;
		METALLIC = 0.45;
		ROUGHNESS = 0.32;
	} else if (v_part < 1.5) {
		ALBEDO = vec3(0.05, 0.06, 0.07);
		METALLIC = 0.3;
		ROUGHNESS = 0.08;
		EMISSION = vec3(0.6, 0.5, 0.35) * 0.15 * night;
	} else if (v_part < 2.5) {
		ALBEDO = vec3(0.9);
		ROUGHNESS = 0.2;
		EMISSION = vec3(1.0, 0.93, 0.8) * 7.0 * night;
	} else if (v_part < 3.5) {
		ALBEDO = vec3(0.5, 0.05, 0.05);
		ROUGHNESS = 0.3;
		EMISSION = vec3(1.0, 0.1, 0.06) * (0.4 + 4.0 * night);
	} else if (v_part < 4.5) {
		ALBEDO = vec3(0.07, 0.09, 0.11);
		METALLIC = 0.2;
		ROUGHNESS = 0.08;
		EMISSION = vec3(0.92, 0.96, 1.0) * 1.7 * night;
	} else {
		vec3 stripes[4] = {vec3(0.13, 0.55, 0.28), vec3(0.9, 0.45, 0.1), vec3(0.15, 0.4, 0.75), vec3(0.75, 0.15, 0.2)};
		ALBEDO = stripes[int(clamp(v_hue * 4.0, 0.0, 3.0))];
		ROUGHNESS = 0.35;
	}
}
