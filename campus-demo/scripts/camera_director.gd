extends Node3D
## 镜头导演：四种模式
##   第一人称：镜头就是你的眼睛（见 player.gd）。点一下画面锁定鼠标，Esc 释放
##   上帝视角：像旁观者一样悬在城市上空。WASD 平移、滚轮朝鼠标所指的地方缩放、右键拖动旋转、
##            左键 / 中键拖动抓着地面平移、Q/E 转向、F 回到自己头顶；
##            双击地面：从天上俯冲下去，落到那里变成第一人称
##   巡游：在几个预设机位之间缓慢推拉，自动轮播
##   自由飞行：按住右键转视角，WASD 移动，Q/E 升降，Shift 加速，滚轮调速
## 第一人称 ↔ 上帝视角之间切换时，镜头会飞过去（升空 / 俯冲），不是硬切。

enum Mode { FIRST_PERSON, GOD, TOUR, FREE }
const MODE_NAMES := ["第一人称", "上帝视角", "巡游镜头", "自由飞行"]
const MODE_KEYS := ["fp", "god", "tour", "free"]

signal mode_changed(text: String)

@export var fp_fov := 72.0
@export var god_fov := 42.0
@export var shot_duration := 11.0
## 上帝视角的移轴（微缩模型）景深
@export var tilt_shift := true

var mode := Mode.FIRST_PERSON
var player: Node3D
var hud: Node
var sun: DirectionalLight3D
var shots: Array = []
var shot_index := 0
var shot_time := 0.0
## >= 0 时巡游镜头停在这个进度（截图用）
var hold_shot_progress := -1.0
## 可步行范围（双击俯冲时检查），由 main 设置
var walk_area := Rect2()

@onready var camera: Camera3D = $Camera3D
var attrs := CameraAttributesPractical.new()
var _t := 0.0
# 自由飞行
var _yaw := 0.0
var _pitch := 0.0
var _free_speed := 8.0
var _rmb := false
# 上帝视角：显示值 + 目标值（目标值由输入改变，显示值平滑跟过去）
var _g_target := Vector3.ZERO
var _g_yaw := 0.0
var _g_pitch := -0.75
var _g_dist := 160.0
var _gw_target := Vector3.ZERO
var _gw_yaw := 0.0
var _gw_pitch := -0.75
var _gw_dist := 160.0
var _g_rotating := false
var _g_panning := false
# 镜头过渡
var _tr_active := false
var _tr_t := 0.0
var _tr_dur := 1.4
var _tr_from := Transform3D.IDENTITY
var _tr_from_fov := 60.0
var _sprint_fov := 0.0


func _ready() -> void:
	camera.attributes = attrs
	camera.near = 0.06
	camera.far = 9000.0
	camera.current = true


# ---------------------------------------------------------------- 对外接口

func set_mode(m: int, animate := false) -> void:
	var prev := mode
	mode = clampi(m, 0, Mode.size() - 1) as Mode
	_release_mouse()
	_g_rotating = false
	_g_panning = false
	if animate and ((prev == Mode.FIRST_PERSON and mode == Mode.GOD) or (prev == Mode.GOD and mode == Mode.FIRST_PERSON)):
		_start_transition(1.5 if mode == Mode.FIRST_PERSON else 1.2)
	else:
		_tr_active = false
	match mode:
		Mode.FREE:
			var e := camera.global_basis.get_euler()
			_pitch = e.x
			_yaw = e.y
		Mode.TOUR:
			shot_time = 0.0
		Mode.GOD:
			if prev == Mode.FIRST_PERSON and player:
				_god_over_player()
			elif prev != Mode.GOD:
				_god_from_camera()
	if player and player.has_method("show_marker"):
		player.show_marker(mode == Mode.GOD, _g_dist)
	if mode == Mode.TOUR and not shots.is_empty():
		_announce_shot()
	else:
		mode_changed.emit(MODE_NAMES[mode])


func next_mode() -> void:
	set_mode((mode + 1) % Mode.size(), true)


## 第一人称 ↔ 上帝视角
func toggle_god() -> void:
	set_mode(Mode.FIRST_PERSON if mode == Mode.GOD else Mode.GOD, true)


## 角色该不该响应键盘鼠标
func first_person_active() -> bool:
	return mode == Mode.FIRST_PERSON and not _tr_active


## 自由镜头直接摆到某个位置（截图用）
func place_free(pos: Vector3, yaw_deg: float, pitch_deg: float) -> void:
	set_mode(Mode.FREE)
	camera.global_position = pos
	_yaw = deg_to_rad(yaw_deg)
	_pitch = deg_to_rad(pitch_deg)


## 上帝视角直接摆好（截图用）：看向地面上的 (x, z)，yaw 0 = 从南往北看
func place_god(x: float, z: float, yaw_deg: float, pitch_deg: float, dist: float) -> void:
	set_mode(Mode.GOD)
	_gw_target = Vector3(x, 0.0, z)
	_gw_yaw = deg_to_rad(yaw_deg)
	_gw_pitch = deg_to_rad(pitch_deg)
	_gw_dist = dist
	_g_snap()


## 从上帝视角俯冲到地面上的某一点，变成第一人称
func dive_to(ground: Vector3, look_yaw := INF) -> bool:
	if walk_area.size.x > 0.0 and not walk_area.has_point(Vector2(ground.x, ground.z)):
		mode_changed.emit("那里超出了可步行的范围")
		return false
	if player == null:
		return false
	var y := _ground_height(ground)
	var ly: float = look_yaw if look_yaw != INF else _g_yaw
	player.teleport(Vector3(ground.x, y, ground.z), ly)
	set_mode(Mode.FIRST_PERSON, true)
	return true


func hint_text() -> String:
	match mode:
		Mode.FIRST_PERSON:
			if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
				return "点一下画面开始看四周（鼠标会被锁定，按 Esc 释放）"
		Mode.GOD:
			return "WASD 平移 · 滚轮缩放 · 右键拖动旋转 · 左键拖动平移 · 双击地面降落 · F 回到自己 · V 回到第一人称"
	return ""


# ---------------------------------------------------------------- 每帧

func _process(delta: float) -> void:
	_t += delta
	match mode:
		Mode.FIRST_PERSON:
			_first_person(delta)
		Mode.GOD:
			_god(delta)
		Mode.TOUR:
			_tour(delta)
		Mode.FREE:
			_free(delta)
	if _tr_active:
		_apply_transition(delta)
	if player and player.has_method("show_marker") and mode == Mode.GOD:
		player.show_marker(true, camera.global_position.distance_to(player.global_position))
	_update_shadow_range()


# ---------------------------------------------------------------- 第一人称

func _first_person(delta: float) -> void:
	if player == null:
		return
	camera.global_transform = player.eye_transform()
	var sprint: bool = player.get("sprinting") and float(player.get("speed")) > 2.0
	_sprint_fov = lerpf(_sprint_fov, 7.0 if sprint else 0.0, 1.0 - exp(-delta * 4.0))
	camera.fov = fp_fov + _sprint_fov
	_dof(false, 100.0, 50.0, false, 1.0, 1.0, 0.0)


# ---------------------------------------------------------------- 上帝视角

func _god_over_player() -> void:
	var p := player.global_position
	var f: Vector3 = player.forward() if player.has_method("forward") else Vector3.FORWARD
	_gw_yaw = atan2(-f.x, -f.z)
	_gw_pitch = deg_to_rad(-48.0)
	_gw_dist = 140.0
	_gw_target = Vector3(p.x, 0.0, p.z) + f * 50.0
	_g_snap()


func _god_from_camera() -> void:
	var f := -camera.global_basis.z
	_gw_yaw = atan2(-f.x, -f.z) if Vector2(f.x, f.z).length() > 0.05 else 0.0
	_gw_pitch = clampf(asin(clampf(f.y, -1.0, 1.0)), deg_to_rad(-88.0), deg_to_rad(-12.0))
	var ground := _ray_ground(camera.global_position, f)
	_gw_target = ground if ground != Vector3.INF else Vector3(camera.global_position.x, 0.0, camera.global_position.z)
	_gw_dist = clampf(camera.global_position.distance_to(_gw_target), 20.0, 4000.0)
	_g_snap()


func _g_snap() -> void:
	_g_target = _gw_target
	_g_yaw = _gw_yaw
	_g_pitch = _gw_pitch
	_g_dist = _gw_dist


func _god_pose() -> Transform3D:
	var b := Basis.from_euler(Vector3(_g_pitch, _g_yaw, 0.0))
	var pos := _g_target + b.z * _g_dist
	pos.y = maxf(pos.y, 3.0)
	return Transform3D(b, pos)


func _god(delta: float) -> void:
	var pan := Vector3.ZERO
	var b := Basis(Vector3.UP, _gw_yaw)
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP):
		pan += b * Vector3.FORWARD
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN):
		pan -= b * Vector3.FORWARD
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT):
		pan += b * Vector3.RIGHT
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT):
		pan -= b * Vector3.RIGHT
	var stick := Vector2(Input.get_joy_axis(0, JOY_AXIS_LEFT_X), Input.get_joy_axis(0, JOY_AXIS_LEFT_Y))
	if stick.length() > 0.2:
		pan += b * Vector3(stick.x, 0.0, stick.y)
	if pan != Vector3.ZERO:
		var spd := clampf(_gw_dist * 0.9, 8.0, 2500.0) * (3.0 if Input.is_physical_key_pressed(KEY_SHIFT) else 1.0)
		_gw_target += pan.limit_length(1.0) * spd * delta
	var turn := 0.0
	if Input.is_physical_key_pressed(KEY_Q):
		turn += 1.0
	if Input.is_physical_key_pressed(KEY_E):
		turn -= 1.0
	var rs := Input.get_joy_axis(0, JOY_AXIS_RIGHT_X)
	if absf(rs) > 0.2:
		turn -= rs
	_gw_yaw += turn * delta * 1.2
	var rv := Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y)
	if absf(rv) > 0.2:
		_gw_pitch = clampf(_gw_pitch - rv * delta, deg_to_rad(-88.0), deg_to_rad(-12.0))
	# 城市范围内活动
	_gw_target.x = clampf(_gw_target.x, -4200.0, 4200.0)
	_gw_target.z = clampf(_gw_target.z, -4200.0, 4200.0)
	var k := 1.0 - exp(-delta * 7.0)
	_g_target = _g_target.lerp(_gw_target, k)
	_g_yaw = lerp_angle(_g_yaw, _gw_yaw, k)
	_g_pitch = lerpf(_g_pitch, _gw_pitch, k)
	_g_dist = lerpf(_g_dist, _gw_dist, k)
	if not _tr_active:
		camera.global_transform = _god_pose()
		camera.fov = god_fov
	# 移轴：只有焦点附近清楚，远近都虚一点，像在看微缩模型
	if tilt_shift and _g_dist < 900.0:
		var amt := 0.05 * (1.0 - smoothstep(300.0, 900.0, _g_dist))
		_dof(true, _g_dist * 1.25, _g_dist * 0.9, true, _g_dist * 0.7, _g_dist * 0.45, amt)
	else:
		_dof(false, 100.0, 50.0, false, 1.0, 1.0, 0.0)


func _god_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		match mb.button_index:
			MOUSE_BUTTON_RIGHT:
				_g_rotating = mb.pressed
				Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if mb.pressed else Input.MOUSE_MODE_VISIBLE
			MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MIDDLE:
				if mb.pressed and mb.double_click and mb.button_index == MOUSE_BUTTON_LEFT:
					_g_panning = false
					var hit := _mouse_ground(mb.position)
					if hit != Vector3.INF:
						dive_to(hit)
					return
				_g_panning = mb.pressed
			MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
				if not mb.pressed:
					return
				var zin := mb.button_index == MOUSE_BUTTON_WHEEL_UP
				var f := 1.0 / 1.18 if zin else 1.18
				var new_dist := clampf(_gw_dist * f, 18.0, 4000.0)
				# 朝鼠标所指的地方缩放
				var hit := _mouse_ground(mb.position)
				if hit != Vector3.INF and zin:
					_gw_target = _gw_target.lerp(hit, 1.0 - new_dist / _gw_dist)
				_gw_dist = new_dist
	elif event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if _g_rotating:
			_gw_yaw -= mm.relative.x * 0.004
			_gw_pitch = clampf(_gw_pitch - mm.relative.y * 0.003, deg_to_rad(-88.0), deg_to_rad(-12.0))
		elif _g_panning:
			var vh := float(get_viewport().get_visible_rect().size.y)
			var dist := camera.global_position.distance_to(_g_target)
			var m_per_px := 2.0 * dist * tan(deg_to_rad(camera.fov) * 0.5) / maxf(vh, 1.0)
			var b := Basis(Vector3.UP, _gw_yaw)
			var stretch := 1.0 / maxf(sin(-_g_pitch), 0.3)
			_gw_target -= (b * Vector3.RIGHT) * mm.relative.x * m_per_px
			_gw_target -= (b * Vector3.FORWARD) * -mm.relative.y * m_per_px * stretch


func _mouse_ground(screen: Vector2) -> Vector3:
	var o := camera.project_ray_origin(screen)
	var d := camera.project_ray_normal(screen)
	return _ray_ground(o, d)


## 射线和场景（有碰撞的部分）求交，打不到就和 y = 0 的地面求交
func _ray_ground(o: Vector3, d: Vector3) -> Vector3:
	var space := get_world_3d().direct_space_state
	if space:
		var q := PhysicsRayQueryParameters3D.create(o, o + d * 6000.0, 1)
		if player is CollisionObject3D:
			q.exclude = [(player as CollisionObject3D).get_rid()]
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			return hit["position"]
	if d.y < -0.001:
		var t := -o.y / d.y
		return o + d * t
	return Vector3.INF


func _ground_height(p: Vector3) -> float:
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(Vector3(p.x, p.y + 40.0, p.z), Vector3(p.x, -5.0, p.z), 1)
	if player is CollisionObject3D:
		q.exclude = [(player as CollisionObject3D).get_rid()]
	var hit := space.intersect_ray(q)
	return float(hit["position"].y) + 0.02 if not hit.is_empty() else 0.05


# ---------------------------------------------------------------- 过渡（升空 / 俯冲）

func _start_transition(dur: float) -> void:
	_tr_active = true
	_tr_t = 0.0
	_tr_dur = dur
	_tr_from = camera.global_transform
	_tr_from_fov = camera.fov


func _apply_transition(delta: float) -> void:
	_tr_t += delta / _tr_dur
	var e := clampf(_tr_t, 0.0, 1.0)
	e = e * e * (3.0 - 2.0 * e)
	var to: Transform3D
	var to_fov: float
	if mode == Mode.FIRST_PERSON:
		to = player.eye_transform()
		to_fov = fp_fov
	else:
		to = _god_pose()
		to_fov = god_fov
	var pos := _tr_from.origin.lerp(to.origin, e)
	# 俯冲时先保持高度再落下，路径是一条弧线
	if mode == Mode.FIRST_PERSON:
		pos.y = lerpf(_tr_from.origin.y, to.origin.y, e * e)
	var q := _tr_from.basis.get_rotation_quaternion().slerp(to.basis.get_rotation_quaternion(), e)
	camera.global_transform = Transform3D(Basis(q), pos)
	camera.fov = lerpf(_tr_from_fov, to_fov, e)
	if _tr_t >= 1.0:
		_tr_active = false


# ---------------------------------------------------------------- 巡游

func _tour(delta: float) -> void:
	if shots.is_empty():
		return
	if hold_shot_progress < 0.0:
		shot_time += delta
		if shot_time >= shot_duration:
			shot_time = 0.0
			shot_index = (shot_index + 1) % shots.size()
			_announce_shot()
	var s: Dictionary = shots[shot_index % shots.size()]
	var p := hold_shot_progress if hold_shot_progress >= 0.0 else shot_time / shot_duration
	var e := 0.5 - 0.5 * cos(PI * clampf(p, 0.0, 1.0))
	var from: Vector3 = s["from"]
	var look_from: Vector3 = s["look_from"]
	var pos := from.lerp(s["to"], e)
	var look := look_from.lerp(s["look_to"], e)
	camera.fov = s.get("fov", 50.0)
	camera.global_position = pos
	camera.look_at(look, Vector3.UP)
	_dof(true, pos.distance_to(look) + 25.0, 80.0, false, 1.0, 1.0, 0.04)


func _announce_shot() -> void:
	var s: Dictionary = shots[shot_index % shots.size()]
	mode_changed.emit("巡游 · %s" % s["name"])
	if hud and hud.has_method("flash"):
		hud.flash()


# ---------------------------------------------------------------- 自由飞行

func _free(delta: float) -> void:
	var b := Basis.from_euler(Vector3(_pitch, _yaw, 0.0))
	var mv := Vector3.ZERO
	if Input.is_physical_key_pressed(KEY_W):
		mv -= b.z
	if Input.is_physical_key_pressed(KEY_S):
		mv += b.z
	if Input.is_physical_key_pressed(KEY_A):
		mv -= b.x
	if Input.is_physical_key_pressed(KEY_D):
		mv += b.x
	if Input.is_physical_key_pressed(KEY_E):
		mv += Vector3.UP
	if Input.is_physical_key_pressed(KEY_Q):
		mv -= Vector3.UP
	var spd := _free_speed * (3.0 if Input.is_physical_key_pressed(KEY_SHIFT) else 1.0)
	if mv != Vector3.ZERO:
		camera.global_position += mv.normalized() * spd * delta
	camera.global_basis = b
	camera.fov = 60.0
	_dof(false, 100.0, 50.0, false, 1.0, 1.0, 0.0)


func _free_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_RIGHT:
			_rmb = mb.pressed
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if _rmb else Input.MOUSE_MODE_VISIBLE
		elif mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_free_speed = minf(_free_speed * 1.25, 300.0)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_free_speed = maxf(_free_speed / 1.25, 1.0)
	elif event is InputEventMouseMotion and _rmb:
		var mm := event as InputEventMouseMotion
		_yaw -= mm.relative.x * 0.0035
		_pitch = clampf(_pitch - mm.relative.y * 0.0035, -1.5, 1.5)


# ---------------------------------------------------------------- 输入分发

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var k := event as InputEventKey
		if k.pressed and not k.echo:
			if k.keycode == KEY_ESCAPE:
				_release_mouse()
			elif k.keycode == KEY_F and mode == Mode.GOD and player:
				_gw_target = Vector3(player.global_position.x, 0.0, player.global_position.z)
				_gw_dist = minf(_gw_dist, 220.0)
	match mode:
		Mode.FIRST_PERSON:
			if event is InputEventMouseButton and (event as InputEventMouseButton).pressed and not _tr_active:
				Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		Mode.GOD:
			_god_input(event)
		Mode.FREE:
			_free_input(event)


func _release_mouse() -> void:
	_rmb = false
	_g_rotating = false
	_g_panning = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


# ---------------------------------------------------------------- 杂项

## 镜头越高，太阳阴影覆盖得越远（上帝视角里整片街区都有影子）
func _update_shadow_range() -> void:
	if sun == null:
		return
	var alt := camera.global_position.y
	var want := clampf(alt * 3.0, 140.0, 1600.0) if mode == Mode.GOD or mode == Mode.FREE else 140.0
	if absf(sun.directional_shadow_max_distance - want) > want * 0.08:
		sun.directional_shadow_max_distance = want


func _dof(far_on: bool, far_d: float, far_t: float, near_on: bool, near_d: float, near_t: float, amount: float) -> void:
	attrs.dof_blur_far_enabled = far_on
	attrs.dof_blur_far_distance = far_d
	attrs.dof_blur_far_transition = far_t
	attrs.dof_blur_near_enabled = near_on
	attrs.dof_blur_near_distance = near_d
	attrs.dof_blur_near_transition = near_t
	attrs.dof_blur_amount = amount
