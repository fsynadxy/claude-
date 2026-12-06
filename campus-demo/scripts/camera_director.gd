extends Node3D
## 镜头导演：四种模式
##   第三人称：镜头跟在角色身后，按住鼠标左键或右键拖动转视角，滚轮拉远拉近，Q/E 也能转；
##            镜头被墙挡住时会自动往前收，不会穿墙
##   跟拍：固定从南边侧面跟着角色（像横版游戏 / 散步视频），带一点手持晃动和景深
##   巡游：在几个预设机位之间缓慢推拉，自动轮播
##   自由：按住右键转视角，WASD 移动，Q/E 升降，Shift 加速，滚轮调速（这时键盘不控制角色）

enum Mode { FOLLOW, TRACK, TOUR, FREE }
const MODE_NAMES := ["第三人称", "跟拍镜头", "巡游镜头", "自由镜头"]
const MODE_KEYS := ["follow", "track", "tour", "free"]

signal mode_changed(text: String)

@export var track_distance := 7.0
@export var track_height := 1.3
@export var track_fov := 36.0
@export var follow_fov := 46.0
@export var shot_duration := 11.0

var mode := Mode.FOLLOW
var player: Node3D
var hud: Node
var shots: Array = []
var shot_index := 0
var shot_time := 0.0
## >= 0 时巡游镜头停在这个进度（截图用）
var hold_shot_progress := -1.0

@onready var camera: Camera3D = $Camera3D
var attrs := CameraAttributesPractical.new()
var _pos := Vector3.ZERO
var _look := Vector3.ZERO
var _snap := true
var _yaw := 0.0
var _pitch := 0.0
var _free_speed := 8.0
var _rmb := false
var _drag := false
var _t := 0.0
# 第三人称
var _f_yaw := 0.0
var _f_pitch := -0.16
var _f_dist := 6.0
var _f_cur_dist := 6.0
var _f_pivot := Vector3.ZERO


func _ready() -> void:
	camera.attributes = attrs
	camera.near = 0.08
	camera.far = 9000.0
	camera.current = true


func set_mode(m: int) -> void:
	mode = clampi(m, 0, Mode.size() - 1) as Mode
	_snap = true
	_release_mouse()
	if mode == Mode.FREE:
		var e := camera.global_basis.get_euler()
		_pitch = e.x
		_yaw = e.y
	elif mode == Mode.TOUR:
		shot_time = 0.0
	elif mode == Mode.FOLLOW:
		# 从当前画面的朝向接过来，切换时不会突然转身
		var f := -camera.global_basis.z
		if Vector2(f.x, f.z).length() > 0.1:
			_f_yaw = atan2(-f.x, -f.z)
	if mode == Mode.TOUR and not shots.is_empty():
		_announce_shot()
	else:
		mode_changed.emit(MODE_NAMES[mode])


func next_mode() -> void:
	set_mode((mode + 1) % Mode.size())


## 自由镜头直接摆到某个位置（截图用）
func place_free(pos: Vector3, yaw_deg: float, pitch_deg: float) -> void:
	set_mode(Mode.FREE)
	camera.global_position = pos
	_yaw = deg_to_rad(yaw_deg)
	_pitch = deg_to_rad(pitch_deg)


## 第三人称镜头直接摆好（截图用）：yaw 0 = 从南往北看
func place_follow(yaw_deg: float, pitch_deg: float, dist: float) -> void:
	set_mode(Mode.FOLLOW)
	_f_yaw = deg_to_rad(yaw_deg)
	_f_pitch = deg_to_rad(pitch_deg)
	_f_dist = dist
	_f_cur_dist = dist


## 下一帧镜头直接到位，不做平滑（角色瞬移后用）
func snap() -> void:
	_snap = true


## 角色该不该响应键盘（自由镜头时 WASD 归镜头）
func accepts_player_input() -> bool:
	return mode != Mode.FREE


## 角色移动方向的参考：前 = 镜头朝向（水平投影）
func control_yaw() -> float:
	match mode:
		Mode.FOLLOW:
			return _f_yaw
		Mode.TRACK:
			return 0.0
	var f := -camera.global_basis.z
	return atan2(-f.x, -f.z)


func _process(delta: float) -> void:
	_t += delta
	match mode:
		Mode.FOLLOW:
			_follow(delta)
		Mode.TRACK:
			_track(delta)
		Mode.TOUR:
			_tour(delta)
		Mode.FREE:
			_free(delta)


# ---------------------------------------------------------------- 第三人称

func _follow(delta: float) -> void:
	if player == null:
		return
	var turn := 0.0
	if Input.is_physical_key_pressed(KEY_Q):
		turn += 1.0
	if Input.is_physical_key_pressed(KEY_E):
		turn -= 1.0
	var rs := Input.get_joy_axis(0, JOY_AXIS_RIGHT_X)
	if absf(rs) > 0.2:
		turn -= rs * 1.4
	var rv := Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y)
	if absf(rv) > 0.2:
		_f_pitch = clampf(_f_pitch - rv * delta * 1.2, -1.25, 0.14)
	_f_yaw += turn * delta * 1.6
	var target := player.global_position + Vector3(0, 1.2, 0)
	if _snap:
		_f_pivot = target
		_f_cur_dist = _f_dist
		_snap = false
	# 竖直方向跟得慢一点，上台阶时画面不抖
	_f_pivot.x = lerpf(_f_pivot.x, target.x, 1.0 - exp(-delta * 9.0))
	_f_pivot.z = lerpf(_f_pivot.z, target.z, 1.0 - exp(-delta * 9.0))
	_f_pivot.y = lerpf(_f_pivot.y, target.y, 1.0 - exp(-delta * 5.0))
	var b := Basis.from_euler(Vector3(_f_pitch, _f_yaw, 0.0))
	var back := b.z
	# 防穿墙：从角色头部往镜头方向打一条射线，被挡住就把镜头收到挡板前面
	var want := _f_dist
	var space := get_world_3d().direct_space_state
	if space:
		var q := PhysicsRayQueryParameters3D.create(_f_pivot, _f_pivot + back * (_f_dist + 0.3))
		if player is CollisionObject3D:
			q.exclude = [(player as CollisionObject3D).get_rid()]
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			want = maxf(0.6, _f_pivot.distance_to(hit["position"]) - 0.3)
	if want < _f_cur_dist:
		_f_cur_dist = want
	else:
		_f_cur_dist = lerpf(_f_cur_dist, want, 1.0 - exp(-delta * 2.5))
	var pos := _f_pivot + back * _f_cur_dist
	pos.y = maxf(pos.y, 0.25)
	camera.fov = follow_fov
	camera.global_position = pos
	camera.look_at(_f_pivot + Vector3(0, 0.15, 0), Vector3.UP)
	_dof(true, _f_cur_dist + 45.0, 120.0, false, 1.0, 1.0, 0.025)


# ---------------------------------------------------------------- 跟拍

func _track(delta: float) -> void:
	if player == null:
		return
	var w := player.global_position
	var md: Vector3 = player.get("move_dir")
	var desired := w + Vector3(md.x * 0.9, track_height, track_distance)
	var look := w + Vector3(md.x * 1.2, 1.0, 0.0)
	if _snap:
		_pos = desired
		_look = look
		_snap = false
	_pos = _pos.lerp(desired, 1.0 - exp(-delta * 1.8))
	_look = _look.lerp(look, 1.0 - exp(-delta * 2.6))
	var sway := Vector3(sin(_t * 0.63) * 0.05 + sin(_t * 1.7) * 0.015, sin(_t * 0.81) * 0.035, 0.0)
	camera.fov = track_fov
	camera.global_position = _pos + sway
	camera.look_at(_look + sway * 0.4, Vector3.UP)
	var focus := camera.global_position.distance_to(w + Vector3(0, 1.0, 0))
	_dof(true, focus + 6.0, 26.0, true, 4.2, 2.2, 0.065)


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


# ---------------------------------------------------------------- 自由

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


# ---------------------------------------------------------------- 鼠标

func _unhandled_input(event: InputEvent) -> void:
	if mode == Mode.FOLLOW:
		_follow_input(event)
	elif mode == Mode.FREE:
		_free_input(event)


func _follow_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT or mb.button_index == MOUSE_BUTTON_RIGHT:
			_drag = mb.pressed
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if _drag else Input.MOUSE_MODE_VISIBLE
		elif mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_f_dist = maxf(_f_dist / 1.12, 1.6)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_f_dist = minf(_f_dist * 1.12, 40.0)
	elif event is InputEventMouseMotion and _drag:
		var mm := event as InputEventMouseMotion
		_f_yaw -= mm.relative.x * 0.004
		_f_pitch = clampf(_f_pitch - mm.relative.y * 0.003, -1.25, 0.14)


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


func _release_mouse() -> void:
	_drag = false
	_rmb = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _dof(far_on: bool, far_d: float, far_t: float, near_on: bool, near_d: float, near_t: float, amount: float) -> void:
	attrs.dof_blur_far_enabled = far_on
	attrs.dof_blur_far_distance = far_d
	attrs.dof_blur_far_transition = far_t
	attrs.dof_blur_near_enabled = near_on
	attrs.dof_blur_near_distance = near_d
	attrs.dof_blur_near_transition = near_t
	attrs.dof_blur_amount = amount
