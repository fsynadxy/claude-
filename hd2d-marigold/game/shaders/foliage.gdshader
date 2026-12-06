// Tree / bush canopies: the Blender pixel texture plus a gentle wind sway that
// grows with height above the trunk.
shader_type spatial;
render_mode cull_back, diffuse_lambert_wrap;

uniform sampler2D albedo_tex : source_color, filter_nearest_mipmap_anisotropic, repeat_enable;
uniform float sway = 0.035;
uniform float sway_start = 1.4;
uniform float wind_speed = 1.2;
uniform vec3 back_light : source_color = vec3(1.0, 0.62, 0.32);

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float h = max(VERTEX.y - sway_start, 0.0);
	float ph = TIME * wind_speed + w.x * 0.35 + w.z * 0.22;
	float s = sin(ph) + 0.4 * sin(ph * 2.3 + w.y);
	VERTEX.x += s * sway * h;
	VERTEX.z += cos(ph * 0.8) * sway * 0.5 * h;
}

void fragment() {
	vec4 c = texture(albedo_tex, UV);
	ALBEDO = c.rgb;
	ROUGHNESS = 0.92;
	SPECULAR = 0.2;
	// sunset light glowing through the leaves
	BACKLIGHT = back_light * 0.35;
}
