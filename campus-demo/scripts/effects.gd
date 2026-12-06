extends Node3D
## 粒子：飘落的樱花瓣（全天）+ 夜里浮动的萤火光点。
## 发射器跟着镜头走，粒子本身留在世界坐标里，所以会自然地被镜头“穿过”。

var camera: Camera3D
var day_night: Node
var petals: GPUParticles3D
var motes: GPUParticles3D
var _petals_on := true


func _ready() -> void:
	petals = _make_petals()
	add_child(petals)
	motes = _make_motes()
	add_child(motes)


func _process(_delta: float) -> void:
	# 上帝视角飞得很高时，花瓣和萤火只会在半空里乱飘，先藏起来
	var high := camera != null and camera.global_position.y > 45.0
	petals.visible = _petals_on and not high
	motes.visible = not high
	if camera:
		var fwd := -camera.global_basis.z
		fwd.y = 0.0
		if fwd.length_squared() > 0.0001:
			fwd = fwd.normalized()
		global_position = camera.global_position + fwd * 9.0
	if day_night:
		var n: float = day_night.night_factor
		motes.amount_ratio = clampf(n, 0.0, 1.0)
		motes.emitting = n > 0.02


func set_petals(on: bool) -> void:
	_petals_on = on
	petals.emitting = on
	petals.visible = on


func toggle_petals() -> void:
	set_petals(not _petals_on)


func _make_petals() -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.name = "Petals"
	p.amount = 1400
	p.lifetime = 16.0
	p.preprocess = 16.0
	p.local_coords = false
	p.position = Vector3(0, 5.0, 0)
	p.visibility_aabb = AABB(Vector3(-45, -20, -45), Vector3(90, 40, 90))
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(22.0, 5.0, 14.0)
	pm.direction = Vector3(1.0, -0.2, 0.3)
	pm.spread = 35.0
	pm.initial_velocity_min = 0.2
	pm.initial_velocity_max = 0.7
	pm.gravity = Vector3(0.35, -0.45, 0.12)
	pm.damping_min = 0.2
	pm.damping_max = 0.5
	pm.angle_min = -180.0
	pm.angle_max = 180.0
	pm.angular_velocity_min = -140.0
	pm.angular_velocity_max = 140.0
	pm.scale_min = 0.7
	pm.scale_max = 1.3
	pm.scale_curve = _curve_tex([Vector2(0.0, 0.0), Vector2(0.06, 1.0), Vector2(0.9, 1.0), Vector2(1.0, 0.0)])
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 1.4
	pm.turbulence_noise_scale = 3.5
	pm.turbulence_influence_min = 0.05
	pm.turbulence_influence_max = 0.12
	var g := Gradient.new()
	g.set_color(0, Color("ffe3ea"))
	g.set_color(1, Color("f7b5c9"))
	var gt := GradientTexture1D.new()
	gt.gradient = g
	pm.color_initial_ramp = gt
	p.process_material = pm
	var q := QuadMesh.new()
	q.size = Vector2(0.055, 0.04)
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = _petal_texture()
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	mat.alpha_scissor_threshold = 0.5
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.backlight_enabled = true
	mat.backlight = Color(0.55, 0.38, 0.42)
	mat.roughness = 0.8
	q.material = mat
	p.draw_pass_1 = q
	return p


func _make_motes() -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.name = "Fireflies"
	p.amount = 160
	p.lifetime = 7.0
	p.preprocess = 7.0
	p.local_coords = false
	p.position = Vector3(0, -0.4, 0)
	p.visibility_aabb = AABB(Vector3(-30, -10, -30), Vector3(60, 20, 60))
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(18.0, 1.6, 10.0)
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 180.0
	pm.initial_velocity_min = 0.05
	pm.initial_velocity_max = 0.25
	pm.gravity = Vector3(0, 0.03, 0)
	pm.turbulence_enabled = true
	pm.turbulence_noise_strength = 2.0
	pm.turbulence_noise_scale = 2.5
	pm.turbulence_influence_min = 0.1
	pm.turbulence_influence_max = 0.25
	pm.scale_min = 0.6
	pm.scale_max = 1.2
	pm.scale_curve = _curve_tex([Vector2(0.0, 0.0), Vector2(0.2, 1.0), Vector2(0.4, 0.45), Vector2(0.6, 1.0), Vector2(0.8, 0.5), Vector2(1.0, 0.0)])
	p.process_material = pm
	var q := QuadMesh.new()
	q.size = Vector2(0.07, 0.07)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_texture = _dot_texture()
	mat.albedo_color = Color(1.0, 0.92, 0.6)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.emission_enabled = true
	mat.emission = Color(1.0, 0.85, 0.45)
	mat.emission_energy_multiplier = 5.0
	q.material = mat
	p.draw_pass_1 = q
	return p


func _curve_tex(points: Array) -> CurveTexture:
	var c := Curve.new()
	for pt in points:
		c.add_point(pt)
	var t := CurveTexture.new()
	t.curve = c
	return t


## 程序化生成的花瓣贴图：椭圆 + 尖端一个小缺口
func _petal_texture() -> ImageTexture:
	var s := 32
	var img := Image.create_empty(s, s, false, Image.FORMAT_RGBA8)
	for y in s:
		for x in s:
			var u := (x + 0.5) / s * 2.0 - 1.0
			var v := (y + 0.5) / s * 2.0 - 1.0
			var d := u * u / 0.95 + v * v / 0.5
			var notch := u > 0.62 and absf(v) < (u - 0.62) * 0.9
			var a := 1.0 if d < 1.0 and not notch else 0.0
			var k := clampf(1.0 - d, 0.0, 1.0)
			img.set_pixel(x, y, Color(1.0, lerpf(0.92, 0.8, k), lerpf(0.95, 0.86, k), a))
	return ImageTexture.create_from_image(img)


## 柔和的圆点贴图（萤火）
func _dot_texture() -> ImageTexture:
	var s := 32
	var img := Image.create_empty(s, s, false, Image.FORMAT_RGBA8)
	for y in s:
		for x in s:
			var u := (x + 0.5) / s * 2.0 - 1.0
			var v := (y + 0.5) / s * 2.0 - 1.0
			var a := clampf(1.0 - sqrt(u * u + v * v), 0.0, 1.0)
			img.set_pixel(x, y, Color(1, 1, 1, a * a))
	return ImageTexture.create_from_image(img)
