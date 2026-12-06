extends Node
## Test & demo driver, enabled by user command-line args (after `--`):
##   --selftest       autopilot plays the whole game (works headless), prints a report
##   --shots=DIR      captures a set of screenshots into DIR
##   --demo           scripted trailer playthrough (use with --write-movie)

var main: Node3D
var world: Node3D
var player: CharacterBody3D
var ui: CanvasLayer
var rig: Node3D

# full route through every flower (Blender X/Y); "A" = offer at the altar
const ROUTE := [
	Vector2(0.8, -18.6), Vector2(16.0, -18.6), Vector2(17.2, -17.8),
	Vector2(16.0, -18.6), Vector2(0.6, -18.6), Vector2(0.3, -16.1), Vector2(-6.6, -16.2),
	Vector2(-8.3, -16.2), Vector2(-14.6, -17.2), Vector2(-8.3, -16.2), Vector2(-6.6, -16.2),
	Vector2(-4.6, -13.4), Vector2(-1.2, -14.6), Vector2(0.0, -12.0), Vector2(0.0, -5.0),
	Vector2(8.2, -4.9), Vector2(9.0, -5.35), Vector2(16.2, -5.3), Vector2(16.4, -1.2),
	Vector2(16.4, 2.4), Vector2(17.4, 3.8), Vector2(16.4, 2.0), Vector2(11.2, 1.0),
	Vector2(6.0, 0.9), Vector2(2.5, -1.6), Vector2(-2.5, -1.6), Vector2(-6.0, 0.9),
	Vector2(-12.0, 1.0), Vector2(-16.6, 1.2), Vector2(-17.6, 3.2), Vector2(-16.6, 1.2),
	Vector2(-12.0, 1.0), Vector2(-6.0, 1.0), Vector2(-3.0, 3.0), Vector2(-1.2, 6.6),
	Vector2(0.0, 8.0), Vector2(0.0, 11.8), Vector2(-2.0, 13.4), Vector2(-8.5, 15.0),
	Vector2(-15.0, 15.4), Vector2(-17.4, 14.6), Vector2(-15.0, 15.4), Vector2(-8.5, 15.0),
	Vector2(-3.2, 13.6), Vector2(3.2, 13.6), Vector2(8.5, 15.0), Vector2(15.0, 15.2),
	Vector2(17.6, 14.2), Vector2(15.0, 15.2), Vector2(8.5, 15.0), Vector2(3.0, 13.4),
	Vector2(0.0, 13.5), "A",
]


func _ready() -> void:
	world = main.world
	player = main.player
	ui = main.ui
	rig = main.rig
	ui.auto_advance = true
	if Game.args.has("selftest"):
		_selftest.call_deferred()
	elif Game.args.has("only"):
		_quick.call_deferred()
	elif Game.args.has("shots"):
		_shots.call_deferred()
	else:
		_demo.call_deferred()


# ------------------------------------------------------------------ helpers
func wait(t: float) -> void:
	await get_tree().create_timer(t).timeout


func until(cond: Callable, timeout := 60.0) -> bool:
	var t := 0.0
	while not cond.call():
		await get_tree().process_frame
		t += get_process_delta_time()
		if t > timeout:
			return false
	return true


func gpos(b: Vector2, y := 0.0) -> Vector3:
	return Vector3(b.x, y, -b.y)


func place(b: Vector2, face := 1) -> void:
	var y := 1.6 if b.y > 11.0 else 0.6
	player.teleport(gpos(b, y))
	player.face(face)
	rig.snap()


func shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var dir: String = Game.args.get("shots", "user://shots")
	DirAccess.make_dir_recursive_absolute(dir)
	img.save_png(dir.path_join(name + ".png"))
	print("shot ", name)


## Walk to a Blender-space point, sidestepping if stuck. Pauses during dialogue.
func goto(b: Vector2, run := true, timeout := 25.0) -> bool:
	var target := gpos(b)
	var t := 0.0
	var check_t := 0.0
	var last := player.global_position
	var side := 0.0
	var side_t := 0.0
	while true:
		if ui.is_dialogue_open() or main._busy:
			player.auto_move = Vector2.ZERO
			await get_tree().physics_frame
			continue
		var d := Vector2(target.x - player.global_position.x, target.z - player.global_position.z)
		if d.length() < 0.4:
			return true
		var dir := d.normalized()
		if side_t > 0.0:
			dir = (dir + Vector2(-dir.y, dir.x) * side * 1.4).normalized()
			side_t -= get_physics_process_delta_time()
		player.auto_move = dir
		player.auto_run = run
		await get_tree().physics_frame
		var dt := get_physics_process_delta_time()
		t += dt
		check_t += dt
		if check_t > 0.4:
			if player.global_position.distance_to(last) < 0.12:
				side = 1.0 if randf() < 0.5 else -1.0
				side_t = 0.45
			last = player.global_position
			check_t = 0.0
		if t > timeout:
			push_warning("autopilot: could not reach %s (at %s)" % [b, player.global_position])
			return false
	return false


func stop() -> void:
	player.auto_move = Vector2.ZERO


func collect_all_silently() -> void:
	for f in world.flowers:
		if is_instance_valid(f) and not f.taken:
			f.taken = true
			f.queue_free()
			Game.flowers.append(f.id)
	ui.set_flowers(Game.flowers.size(), Game.TOTAL_FLOWERS, false)


func start_play() -> void:
	main.title()
	await wait(0.3)
	ui.start_pressed.emit()
	await until(func(): return Game.state == Game.State.PLAY)


# ------------------------------------------------------------------ selftest
func _selftest() -> void:
	Engine.time_scale = float(Game.args.get("speed", "4"))
	await start_play()
	var ok := true
	var reached := 0
	for wp in ROUTE:
		if wp is String:
			stop()
			main.interact("altar")
			break
		if await goto(wp):
			reached += 1
		else:
			ok = false
	stop()
	print("SELFTEST waypoints reached: %d / %d" % [reached, ROUTE.size() - 1])
	print("SELFTEST flowers: %d / %d" % [Game.flowers.size(), Game.TOTAL_FLOWERS])
	var done := await until(func(): return Game.finished, 120.0)
	print("SELFTEST ending reached: ", done)
	print("SELFTEST RESULT: ", "PASS" if ok and done and Game.flowers.size() == Game.TOTAL_FLOWERS else "FAIL")
	get_tree().quit(0 if ok and done else 1)


# ------------------------------------------------------------------ screenshots
const VIEWS := [  # name, Blender XY, facing, short walk direction
	["03_start_road", Vector2(0.8, -20.6), 1, Vector2(0.3, 1)],
	["04_plaza", Vector2(1.6, -2.4), -1, Vector2(-1, 0)],
	["05_bridge", Vector2(0.2, -8.6), 1, Vector2(0, -1)],
	["06_farm", Vector2(-9.6, -16.0), -1, Vector2(-1, 0)],
	["07_inn", Vector2(11.0, 0.7), 1, Vector2(1, 0)],
	["08_windmill", Vector2(-11.0, 14.8), -1, Vector2(-1, 0.2)],
	["09_old_tree", Vector2(2.6, 13.3), -1, Vector2(-1, 0)],
]


func _view(v: Array) -> void:
	place(v[1], v[2])
	await wait(0.6)
	player.auto_move = v[3] * 0.6
	await wait(0.9)
	stop()
	await wait(0.5)
	await shot(v[0])


## --only=04_plaza,05_bridge : render just these views (fast iteration on the look)
func _quick() -> void:
	ui.fade(0.0, 0.01)
	ui.show_hud(true)
	Game.set_state(Game.State.PLAY)
	var names: PackedStringArray = String(Game.args["only"]).split(",")
	for v in VIEWS:
		if v[0] in names or "all" in names:
			await _view(v)
	get_tree().quit()


func _shots() -> void:
	main.title()
	await wait(5.0)
	await shot("01_title")
	ui.start_pressed.emit()
	await wait(4.2)
	await shot("02_intro_dialogue")
	await until(func(): return Game.state == Game.State.PLAY)
	for v in VIEWS:
		await _view(v)
	# pickup
	place(Vector2(-6.0, -12.6), 1)
	await wait(0.8)
	player.auto_move = (Vector2(-4.6, -13.4) - Vector2(-6.0, -12.6)).normalized() * Vector2(1, -1) * 0.6
	await until(func(): return Game.flowers.size() > 0, 8.0)
	stop()
	await wait(0.5)
	await shot("10_pickup")
	await until(func(): return not ui.is_dialogue_open(), 15.0)
	# ending
	collect_all_silently()
	place(Vector2(0.0, 13.3), 1)
	await wait(1.0)
	main.interact("altar")
	await wait(7.0)
	await shot("11_offering")
	await until(func(): return world.tree_lights.size() > 0 and world.tree_lights[-1].visible, 30.0)
	await wait(5.5)
	await shot("12_lanterns_dusk")
	await until(func(): return ui._ending.visible, 40.0)
	await wait(2.0)
	await shot("13_fin")
	await until(func(): return Game.finished, 30.0)
	place(Vector2(1.0, -1.6), -1)
	await wait(1.5)
	await shot("14_night_plaza")
	get_tree().quit()


# ------------------------------------------------------------------ demo / trailer
func _demo() -> void:
	main.title()
	await wait(5.5)
	ui.start_pressed.emit()
	await until(func(): return Game.state == Game.State.PLAY)
	# 1) up the main street, west to the pumpkin patch
	for wp in [Vector2(0.3, -16.1), Vector2(-6.6, -16.2), Vector2(-8.3, -16.2), Vector2(-14.6, -17.2)]:
		await goto(wp)
	stop()
	await wait(1.3)
	await until(func(): return not main._busy, 20.0)
	await wait(0.3)
	await _cut()
	# 2) river bank, over the bridge to the plaza and the well
	place(Vector2(-6.2, -14.6), 1)
	await wait(0.5)
	for wp in [Vector2(-4.6, -13.4), Vector2(-1.2, -14.6), Vector2(0.0, -12.0), Vector2(0.0, -5.0), Vector2(8.2, -4.9)]:
		await goto(wp, wp != Vector2(0.0, -5.0))
	stop()
	await wait(0.4)
	await _cut()
	# 3) across the plaza, up the stairs to the hill and the windmill
	place(Vector2(5.8, 0.6), -1)
	await wait(0.4)
	for wp in [Vector2(2.5, -1.6), Vector2(-2.5, -1.6), Vector2(-3.0, 3.0), Vector2(-1.2, 6.6), Vector2(0.0, 8.0),
			Vector2(0.0, 11.8), Vector2(-2.0, 13.4), Vector2(-8.5, 15.0), Vector2(-15.0, 15.4), Vector2(-17.4, 14.6)]:
		await goto(wp)
	stop()
	await wait(0.4)
	await _cut()
	# 4) the last flower, then the offering
	var keep := -1
	for f in world.flowers:
		if is_instance_valid(f) and not f.taken and f.global_position.x > 15.0 and f.global_position.z < -12.0:
			keep = f.id
	for f in world.flowers:
		if is_instance_valid(f) and not f.taken and f.id != keep:
			f.taken = true
			f.queue_free()
			Game.flowers.append(f.id)
	ui.set_flowers(Game.flowers.size(), Game.TOTAL_FLOWERS, false)
	place(Vector2(12.0, 15.2), 1)
	await wait(0.5)
	await goto(Vector2(15.0, 15.2))
	await goto(Vector2(17.6, 14.2))
	stop()
	await wait(1.3)
	await until(func(): return not main._busy, 20.0)
	for wp in [Vector2(15.0, 15.2), Vector2(8.5, 15.0), Vector2(3.0, 13.4), Vector2(0.0, 13.5)]:
		await goto(wp)
	stop()
	main.interact("altar")
	await until(func(): return Game.finished, 90.0)
	await wait(1.0)
	for wp in [Vector2(0.0, 11.8), Vector2(0.0, 8.0), Vector2(2.0, 5.0)]:
		await goto(wp, false)
	stop()
	await wait(2.0)
	await ui.fade(1.0, 1.5)
	get_tree().quit()


func _cut() -> void:
	Game.sfx("whoosh", -12.0)
	await ui.fade(1.0, 0.45)
	await wait(0.15)
	ui.fade(0.0, 0.5)
