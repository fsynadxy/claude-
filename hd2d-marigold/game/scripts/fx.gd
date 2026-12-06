class_name FX
## Small factory for the pixel-art particle effects used around the town.


static func _quad_material(tex: Texture2D, hframes := 1, unshaded := false, emission := 0.0,
		blend_add := false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.particles_anim_h_frames = hframes
	m.particles_anim_v_frames = 1
	m.particles_anim_loop = false
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if blend_add:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	else:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold = 0.5
	if unshaded:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = Color(1, 0.8, 0.55)
		m.emission_energy_multiplier = emission
		m.emission_texture = tex
	return m


static func _particles(amount: int, lifetime: float, size: float, mat: Material, pm: ParticleProcessMaterial) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.amount = amount
	p.lifetime = lifetime
	p.process_material = pm
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	q.material = mat
	p.draw_pass_1 = q
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return p


static func _fade_ramp(peak := 1.0) -> GradientTexture1D:
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 0))
	g.set_color(1, Color(1, 1, 1, 0))
	g.add_point(0.15, Color(1, 1, 1, peak))
	g.add_point(0.8, Color(1, 1, 1, peak))
	var t := GradientTexture1D.new()
	t.gradient = g
	return t


## Autumn leaves drifting down over the area around the camera focus.
static func falling_leaves() -> GPUParticles3D:
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(17, 0.5, 13)
	pm.direction = Vector3(0.4, -1, 0.1)
	pm.spread = 25.0
	pm.initial_velocity_min = 0.3
	pm.initial_velocity_max = 0.8
	pm.gravity = Vector3(0.35, -0.45, 0.05)
	pm.angle_min = -180.0
	pm.angle_max = 180.0
	pm.angular_velocity_min = -120.0
	pm.angular_velocity_max = 120.0
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 1.2
	pm.turbulence_noise_scale = 3.0
	pm.turbulence_influence_min = 0.05
	pm.turbulence_influence_max = 0.15
	pm.anim_offset_min = 0.0
	pm.anim_offset_max = 1.0
	pm.scale_min = 0.8
	pm.scale_max = 1.3
	pm.color_ramp = _fade_ramp()
	var p := _particles(70, 11.0, 0.26, _quad_material(load("res://assets/sprites/fx/leaves.png"), 4), pm)
	p.preprocess = 11.0
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-30, -16, -25), Vector3(60, 26, 50))
	return p


## Glowing dust motes / fireflies floating in the low sunlight.
static func motes() -> GPUParticles3D:
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(11, 1.5, 8)
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 180.0
	pm.initial_velocity_min = 0.05
	pm.initial_velocity_max = 0.2
	pm.gravity = Vector3(0, 0.03, 0)
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 0.6
	pm.turbulence_influence_min = 0.02
	pm.turbulence_influence_max = 0.06
	pm.scale_min = 0.6
	pm.scale_max = 1.4
	pm.color_ramp = _fade_ramp()
	var p := _particles(46, 7.0, 0.07, _quad_material(load("res://assets/sprites/fx/mote.png"), 1, true, 4.0, true), pm)
	p.preprocess = 7.0
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-20, -6, -16), Vector3(40, 14, 32))
	return p


static func chimney_smoke() -> GPUParticles3D:
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 12.0
	pm.initial_velocity_min = 0.35
	pm.initial_velocity_max = 0.6
	pm.gravity = Vector3(0.22, 0.12, 0)
	pm.scale_min = 0.6
	pm.scale_max = 0.9
	var sc := Curve.new()
	sc.add_point(Vector2(0, 0.5))
	sc.add_point(Vector2(1, 1.8))
	var st := CurveTexture.new()
	st.curve = sc
	pm.scale_curve = st
	pm.angle_min = -30.0
	pm.angle_max = 30.0
	pm.color_ramp = _fade_ramp(0.7)
	var m := _quad_material(load("res://assets/sprites/fx/puff.png"))
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(0.92, 0.88, 0.86)
	var p := _particles(10, 5.5, 0.7, m, pm)
	p.preprocess = 5.0
	p.local_coords = false
	return p


static func fountain_spray() -> GPUParticles3D:
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 10.0
	pm.initial_velocity_min = 2.0
	pm.initial_velocity_max = 2.5
	pm.gravity = Vector3(0, -6.5, 0)
	pm.scale_min = 0.6
	pm.scale_max = 1.2
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	pm.emission_sphere_radius = 0.06
	var m := _quad_material(load("res://assets/sprites/fx/mote.png"), 1, true, 0.6, true)
	m.albedo_color = Color(0.55, 0.8, 0.95)
	var p := _particles(70, 0.8, 0.07, m, pm)
	p.preprocess = 1.0
	return p


static func sparkles(amount := 6, radius := 0.35, color := Color(1, 0.85, 0.6)) -> GPUParticles3D:
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	pm.emission_sphere_radius = radius
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 60.0
	pm.initial_velocity_min = 0.1
	pm.initial_velocity_max = 0.35
	pm.gravity = Vector3(0, 0.15, 0)
	pm.color_ramp = _fade_ramp()
	var m := _quad_material(load("res://assets/sprites/fx/sparkle.png"), 1, true, 3.0, true)
	m.albedo_color = color
	var p := _particles(amount, 1.3, 0.16, m, pm)
	p.preprocess = 1.3
	return p


static func petal_burst(radius := 4.0) -> GPUParticles3D:
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	pm.emission_sphere_radius = radius
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 180.0
	pm.initial_velocity_min = 0.3
	pm.initial_velocity_max = 1.4
	pm.gravity = Vector3(0.25, -0.5, 0)
	pm.angle_min = -180.0
	pm.angle_max = 180.0
	pm.angular_velocity_min = -160.0
	pm.angular_velocity_max = 160.0
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 1.0
	pm.turbulence_influence_min = 0.05
	pm.turbulence_influence_max = 0.12
	pm.color_ramp = _fade_ramp()
	pm.scale_min = 0.8
	pm.scale_max = 1.4
	var m := _quad_material(load("res://assets/sprites/fx/petal.png"), 1, false, 0.8)
	var p := _particles(160, 7.0, 0.2, m, pm)
	p.local_coords = false
	p.visibility_aabb = AABB(Vector3(-14, -12, -14), Vector3(28, 24, 28))
	return p
