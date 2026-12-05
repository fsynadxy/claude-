extends Node3D
## 镜头导演：三种模式
##   跟拍：侧面跟着人偶平移，带一点手持晃动和景深（像那种散步视频）
##   巡游：在几个预设机位之间缓慢推拉，自动轮播
##   自由：按住右键转视角，WASD 移动，Q/E 升降，Shift 加速，滚轮调速

enum Mode { TRACK, TOUR, FREE }
const MODE_NAMES := ["跟拍镜头", "巡游镜头", "自由镜头"]

signal mode_changed(text: String)

@export var track_distance := 8.6
@export var track_height := 1.45
@export var track_fov := 36.0
@export var shot_duration := 11.0

var mode := Mode.TRACK
var walker: Node3D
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
var _t := 0.0


func _ready() -> void:
	camera.attributes = attrs
	camera.near = 0.08
	camera.far = 3000.0
	camera.current = true


func set_mode(m: int) -> void:
	mode = clampi(m, 0, 2) as Mode
	_snap = true
	if mode == Mode.FREE:
		var e := camera.global_basis.get_euler()
		_pitch = e.x
		_yaw = e.y
	elif mode == Mode.TOUR:
		shot_time = 0.0
	if mode == Mode.TOUR and not shots.is_empty():
		_announce_shot()
	else:
		mode_changed.emit(MODE_NAMES[mode])


func next_mode() -> void:
	set_mode((mode + 1) % 3)


## 自由镜头直接摆到某个位置（截图用）
func place_free(pos: Vector3, yaw_deg: float, pitch_deg: float) -> void:
	set_mode(Mode.FREE)
	camera.global_position = pos
	_yaw = deg_to_rad(yaw_deg)
	_pitch = deg_to_rad(pitch_deg)


func _process(delta: float) -> void:
	_t += delta
	match mode:
		Mode.TRACK:
			_track(delta)
		Mode.TOUR:
			_tour(delta)
		Mode.FREE:
			_free(delta)


func _track(delta: float) -> void:
	if walker == null:
		return
	var w := walker.global_position
	var md: Vector3 = walker.get("move_dir")
	var desired := w + Vector3(md.x * 0.9, track_height, track_distance)
	var look := w + Vector3(md.x * 1.4, 1.15, 0.0)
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


func _free(delta: float) -> void:
	var b := Basis.from_euler(Vector3(_pitch, _yaw, 0.0))
	var mv := Vector3.ZERO
	if Input.is_key_pressed(KEY_W):
		mv -= b.z
	if Input.is_key_pressed(KEY_S):
		mv += b.z
	if Input.is_key_pressed(KEY_A):
		mv -= b.x
	if Input.is_key_pressed(KEY_D):
		mv += b.x
	if Input.is_key_pressed(KEY_E):
		mv += Vector3.UP
	if Input.is_key_pressed(KEY_Q):
		mv -= Vector3.UP
	var spd := _free_speed * (3.0 if Input.is_key_pressed(KEY_SHIFT) else 1.0)
	if mv != Vector3.ZERO:
		camera.global_position += mv.normalized() * spd * delta
	camera.global_basis = b
	camera.fov = 60.0
	_dof(false, 100.0, 50.0, false, 1.0, 1.0, 0.0)


func _unhandled_input(event: InputEvent) -> void:
	if mode != Mode.FREE:
		return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_RIGHT:
			_rmb = mb.pressed
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if _rmb else Input.MOUSE_MODE_VISIBLE
		elif mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_free_speed = minf(_free_speed * 1.25, 150.0)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_free_speed = maxf(_free_speed / 1.25, 1.0)
	elif event is InputEventMouseMotion and _rmb:
		var mm := event as InputEventMouseMotion
		_yaw -= mm.relative.x * 0.0035
		_pitch = clampf(_pitch - mm.relative.y * 0.0035, -1.5, 1.5)


func _dof(far_on: bool, far_d: float, far_t: float, near_on: bool, near_d: float, near_t: float, amount: float) -> void:
	attrs.dof_blur_far_enabled = far_on
	attrs.dof_blur_far_distance = far_d
	attrs.dof_blur_far_transition = far_t
	attrs.dof_blur_near_enabled = near_on
	attrs.dof_blur_near_distance = near_d
	attrs.dof_blur_near_transition = near_t
	attrs.dof_blur_amount = amount
