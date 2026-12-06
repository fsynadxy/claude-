extends Node3D
## Game flow: title -> intro -> explore & collect -> offering -> ending (dusk).
## Also owns the HD-2D look: golden-hour sun, sky, fog, glow, SSAO, colour grade.

@onready var world: Node3D = $World
@onready var player: CharacterBody3D = $Player
@onready var rig: Node3D = $CameraRig
@onready var ui: CanvasLayer = $UI
@onready var sun: DirectionalLight3D = $Sun
@onready var world_env: WorldEnvironment = $WorldEnvironment

var env: Environment
var sky_mat: ProceduralSkyMaterial
var weather: Node3D
var _current = null
var _busy := false
var _cooldown := 0.0
var _title_t := 0.0


func _ready() -> void:
	# NOTE: keep MSAA off — with MSAA the depth-of-field far blur covers the whole frame.
	_setup_environment()
	player.teleport(world.player_start + Vector3(0, 0.1, 0))
	rig.snap()
	weather = Node3D.new()
	add_child(weather)
	var leaves := FX.falling_leaves()
	leaves.position = Vector3(0, 9, -2)
	weather.add_child(leaves)
	var motes := FX.motes()
	motes.position = Vector3(0, 1.8, 0)
	weather.add_child(motes)
	ui.set_flowers(0, Game.TOTAL_FLOWERS, false)
	Game.flower_collected.connect(_on_flower_collected)
	Game.play_music()
	if Game.args.has("shots") or Game.args.has("demo") or Game.args.has("selftest"):
		var d: Node = load("res://scripts/director.gd").new()
		d.main = self
		add_child(d)
	else:
		title()


# ------------------------------------------------------------------ look
func _setup_environment() -> void:
	env = Environment.new()
	sky_mat = ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.34, 0.46, 0.70)
	sky_mat.sky_horizon_color = Color(1.0, 0.70, 0.47)
	sky_mat.sky_curve = 0.12
	sky_mat.ground_bottom_color = Color(0.22, 0.16, 0.14)
	sky_mat.ground_horizon_color = Color(0.92, 0.64, 0.46)
	sky_mat.sun_angle_max = 25.0
	sky_mat.sun_curve = 0.1
	var sky := Sky.new()
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.85
	env.ambient_light_sky_contribution = 0.85
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY

	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.0
	env.tonemap_white = 6.0

	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 1.8
	env.ssao_power = 1.6

	env.glow_enabled = true
	env.glow_intensity = 0.75
	env.glow_strength = 1.05
	env.glow_bloom = 0.08
	env.glow_hdr_threshold = 0.95
	env.glow_hdr_scale = 2.0
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	for i in 7:
		env.set_glow_level(i, [0.0, 0.6, 1.0, 1.0, 0.8, 0.5, 0.0][i])

	env.fog_enabled = true
	env.fog_light_color = Color(0.96, 0.70, 0.52)
	env.fog_light_energy = 1.0
	env.fog_sun_scatter = 0.35
	env.fog_density = 0.0055
	env.fog_aerial_perspective = 0.45
	env.fog_sky_affect = 0.5

	env.volumetric_fog_enabled = not Game.args.has("novolfog")
	env.volumetric_fog_density = 0.012
	env.volumetric_fog_albedo = Color(1.0, 0.86, 0.72)
	env.volumetric_fog_anisotropy = 0.6
	env.volumetric_fog_length = 70.0
	env.volumetric_fog_ambient_inject = 0.25
	env.volumetric_fog_sky_affect = 0.0

	env.adjustment_enabled = true
	env.adjustment_brightness = 1.02
	env.adjustment_contrast = 1.07
	env.adjustment_saturation = 1.15
	world_env.environment = env

	# low golden-hour sun from the west / south-west
	sun.light_color = Color(1.0, 0.77, 0.54)
	sun.light_energy = 1.9
	sun.shadow_enabled = true
	sun.shadow_blur = 1.2
	sun.light_angular_distance = 1.2
	sun.directional_shadow_max_distance = 70.0
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.light_volumetric_fog_energy = 1.4
	var d := Vector3(0.72, -0.44, -0.42).normalized()
	sun.global_transform = Transform3D(Basis.looking_at(d, Vector3.UP), Vector3.ZERO)


func to_dusk(time := 6.0) -> void:
	var tw := create_tween().set_parallel(true).set_trans(Tween.TRANS_SINE)
	tw.tween_property(sun, "light_energy", 0.5, time)
	tw.tween_property(sun, "light_color", Color(0.95, 0.55, 0.6), time)
	tw.tween_property(sky_mat, "sky_top_color", Color(0.10, 0.12, 0.30), time)
	tw.tween_property(sky_mat, "sky_horizon_color", Color(0.80, 0.40, 0.42), time)
	tw.tween_property(sky_mat, "ground_horizon_color", Color(0.45, 0.28, 0.36), time)
	tw.tween_property(env, "ambient_light_energy", 0.45, time)
	tw.tween_property(env, "fog_light_color", Color(0.42, 0.30, 0.45), time)
	tw.tween_property(env, "volumetric_fog_albedo", Color(0.7, 0.62, 0.85), time)
	tw.tween_property(env, "glow_intensity", 1.0, time)
	for l in world.lamp_lights:
		tw.tween_property(l, "light_energy", 2.6, time)
	if world.window_material:
		tw.tween_property(world.window_material, "emission_energy_multiplier", 2.2, time)
	if world.lamp_material:
		tw.tween_property(world.lamp_material, "emission_energy_multiplier", 7.0, time)


# ------------------------------------------------------------------ flow
func title() -> void:
	Game.set_state(Game.State.TITLE)
	player.input_enabled = false
	ui.show_hud(false)
	ui.show_title(true)
	ui.fade(0.0, 1.5)
	await ui.start_pressed
	Game.sfx("confirm", -8.0)
	start_game()


func start_game() -> void:
	Game.set_state(Game.State.CUTSCENE)
	ui.show_title(false)
	rig.override_focus = null
	rig.override_distance = null
	await get_tree().create_timer(1.4).timeout
	_busy = true
	await ui.dialogue(Story.intro())
	_busy = false
	ui.show_hud(true)
	Game.set_state(Game.State.PLAY)
	player.input_enabled = true


func _process(delta: float) -> void:
	weather.global_position = rig.focus
	world.update_occlusion(rig.camera, player.global_position, delta)
	_cooldown = maxf(0.0, _cooldown - delta)
	if Game.state == Game.State.TITLE:
		_title_t += delta
		rig.override_focus = Vector3(sin(_title_t * 0.06) * 7.0, 0.0, -4.0 + cos(_title_t * 0.045) * 3.0)
		rig.override_distance = 21.0
		return
	_check_flowers()
	if Game.state != Game.State.PLAY or _busy:
		ui.hide_prompt()
		return
	_current = world.nearest_interactable(player.global_position)
	if _current != null:
		var it: Dictionary = _current
		var sp: Vector2 = rig.camera.unproject_position(it.pos + Vector3(0, 2.2, 0))
		var label := "供奉" if it.id == "altar" and Game.has_all_flowers() else "调查"
		ui.show_prompt(sp, label)
		if Input.is_action_just_pressed(&"interact") and _cooldown <= 0.0:
			interact(it.id)
	else:
		ui.hide_prompt()


func _check_flowers() -> void:
	for f in world.flowers:
		if not is_instance_valid(f) or f.taken:
			continue
		var d := Vector2(player.global_position.x - f.global_position.x, player.global_position.z - f.global_position.z)
		if d.length() < 0.85 and absf(player.global_position.y - f.global_position.y) < 1.5:
			f.take()
			Game.sfx("pickup", -4.0)
			Game.collect_flower(f.id)


func _on_flower_collected(count: int, total: int) -> void:
	ui.set_flowers(count, total)
	ui.toast("获得了橘灯花！（%d / %d）" % [count, total])
	if count == 1 or count == total:
		await get_tree().create_timer(0.9).timeout
		while _busy or ui.is_dialogue_open():
			await get_tree().process_frame
		if Game.state == Game.State.PLAY:
			await say(Story.first_flower() if count == 1 else Story.all_flowers())


func say(lines: Array) -> void:
	if lines.is_empty():
		return
	_busy = true
	player.input_enabled = false
	ui.hide_prompt()
	await ui.dialogue(lines)
	_busy = false
	_cooldown = 0.25
	if Game.state == Game.State.PLAY:
		player.input_enabled = true


func interact(id: String) -> void:
	if id == "altar" and Game.has_all_flowers() and not Game.finished:
		ending()
		return
	if id == "altar" and Game.finished:
		await say(Story.after_ending())
		return
	await say(Story.for_id(id, Game.flowers.size(), Game.TOTAL_FLOWERS))


# ------------------------------------------------------------------ ending
func ending() -> void:
	Game.set_state(Game.State.CUTSCENE)
	_busy = true
	player.input_enabled = false
	ui.hide_prompt()
	# walk to the altar
	var goal: Vector3 = world.altar_point
	var t := 0.0
	while Vector2(player.global_position.x - goal.x, player.global_position.z - goal.z).length() > 0.25 and t < 3.0:
		var dv: Vector3 = goal - player.global_position
		player.auto_move = Vector2(dv.x, dv.z).normalized() * 0.7
		t += get_process_delta_time()
		await get_tree().process_frame
	player.auto_move = Vector2.ZERO
	await ui.dialogue(Story.offering())
	rig.override_focus = world.altar_top + Vector3(0, 0.6, -1.2)
	rig.override_distance = 19.0
	Game.fade_music(-14.0, 2.0)
	await get_tree().create_timer(1.2).timeout

	# the flowers fly up into the tree and become lanterns
	var tex: Texture2D = load("res://assets/sprites/flower.png")
	var pts: Array[Vector3] = world.tree_lantern_points
	for i in pts.size():
		var s := Sprite3D.new()
		s.texture = tex
		s.pixel_size = 0.026
		s.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		s.shaded = false
		s.modulate = Color(2.0, 1.5, 1.1)
		add_child(s)
		s.global_position = player.global_position + Vector3(0, 1.2, 0)
		var p0: Vector3 = s.global_position
		var p1: Vector3 = pts[i]
		var mid: Vector3 = (p0 + p1) / 2 + Vector3(0, 2.5, 0)
		var tw := create_tween()
		tw.tween_method(func(k: float): s.global_position = p0.lerp(mid, k).lerp(mid.lerp(p1, k), k),
				0.0, 1.0, 1.1).set_trans(Tween.TRANS_SINE)
		var light: OmniLight3D = world.tree_lights[i]
		tw.tween_callback(func():
			s.queue_free()
			light.visible = true
			create_tween().tween_property(light, "light_energy", 2.4, 0.6)
			Game.sfx("pickup", -10.0, 1.0 + i * 0.06))
		await get_tree().create_timer(0.32).timeout
	await get_tree().create_timer(1.3).timeout

	# bloom: lanterns glow, petals rain, dusk falls, the bell rings
	Game.sfx("bloom", -2.0)
	if world.lantern_material:
		create_tween().tween_property(world.lantern_material, "emission_energy_multiplier", 2.2, 2.5)
	var petals := FX.petal_burst(4.5)
	add_child(petals)
	petals.global_position = world.tree_top
	var sp2 := FX.sparkles(40, 4.0, Color(1, 0.8, 0.5))
	add_child(sp2)
	sp2.global_position = world.tree_top
	to_dusk(6.0)
	rig.override_distance = 23.0
	await get_tree().create_timer(2.2).timeout
	for k in 3:
		Game.sfx("bell", -6.0)
		await get_tree().create_timer(1.7).timeout
	Game.fade_music(-7.0, 3.0)
	rig.override_focus = null
	rig.override_distance = null
	await ui.dialogue(Story.finale())
	ui.show_hud(false)
	ui.show_ending(true)
	await get_tree().create_timer(6.0).timeout
	ui.show_ending(false)
	ui.show_hud(true)
	Game.finished = true
	Game.set_state(Game.State.PLAY)
	_busy = false
	_cooldown = 0.5
	player.input_enabled = true
