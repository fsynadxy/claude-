// Camera-facing pixel grass tufts drawn with a MultiMesh.
// INSTANCE_CUSTOM.r = atlas column (0..3), .g = brightness variation.
shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap;

uniform sampler2D tufts : source_color, filter_nearest, repeat_disable;
uniform float columns = 4.0;
uniform float sway = 0.07;

varying float shade;

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float top = 1.0 - UV.y;
	float ph = TIME * 1.7 + w.x * 0.55 + w.z * 0.35;
	VERTEX.x += (sin(ph) + 0.35 * sin(ph * 2.7)) * sway * top;
	NORMAL = vec3(0.0, 1.0, 0.0);   // light the card like the ground it grows from
	UV.x = (UV.x + floor(INSTANCE_CUSTOM.r * columns + 0.5)) / columns;
	shade = INSTANCE_CUSTOM.g;
}

void fragment() {
	vec4 c = texture(tufts, UV);
	if (c.a < 0.5) {
		discard;
	}
	ALBEDO = c.rgb * (0.85 + 0.3 * shade);
	ROUGHNESS = 0.95;
	SPECULAR = 0.1;
}
