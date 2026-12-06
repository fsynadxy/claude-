extends Node3D
## HD-2D camera: fixed yaw, steep pitch, narrow FOV, smooth follow and a
## tilt-shift depth of field (near and far blur around the focus distance).

@export var target_path: NodePath
@export var distance := 14.0
@export var pitch_deg := 33.0
@export var fov := 30.0
@export var look_height := 0.9
@export var follow_speed := 4.0
@export var bounds_x := Vector2(-14.5, 14.5)
@export var bounds_z := Vector2(-21.0, 21.5)
@export var dof_amount := 0.11

@onready var camera: Camera3D = $Camera3D

var target: Node3D
var focus := Vector3.ZERO          # smoothed look-at point
var override_focus = null          # Vector3 or null (used by cutscenes)
var override_distance = null
var _dist := 14.0
var _attrs: CameraAttributesPractical


func _ready() -> void:
	target = get_node_or_null(target_path)
	_dist = distance
	camera.fov = fov
	camera.near = 0.3
	camera.far = 260.0
	_attrs = CameraAttributesPractical.new()
	_attrs.dof_blur_far_enabled = true
	_attrs.dof_blur_near_enabled = true
	_attrs.dof_blur_amount = float(Game.args.get("dof", str(dof_amount)))
	if Game.args.has("nodof"):
		_attrs.dof_blur_far_enabled = false
		_attrs.dof_blur_near_enabled = false
	camera.attributes = _attrs
	if target:
		focus = _clamp(target.global_position)
	_apply(1.0)


func snap() -> void:
	if target:
		focus = _clamp(target.global_position)
	_apply(1.0)


func _clamp(p: Vector3) -> Vector3:
	return Vector3(clampf(p.x, bounds_x.x, bounds_x.y), p.y, clampf(p.z, bounds_z.x, bounds_z.y))


func _process(delta: float) -> void:
	if Input.is_action_pressed(&"zoom_in"):
		distance = clampf(distance - 8.0 * delta, 10.0, 24.0)
	if Input.is_action_pressed(&"zoom_out"):
		distance = clampf(distance + 8.0 * delta, 10.0, 24.0)
	_apply(clampf(follow_speed * delta, 0.0, 1.0))


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			distance = clampf(distance - 0.8, 10.0, 24.0)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			distance = clampf(distance + 0.8, 10.0, 24.0)


func _apply(t: float) -> void:
	var goal: Vector3
	if override_focus != null:
		goal = override_focus
	elif target:
		goal = _clamp(target.global_position)
	else:
		goal = focus
	focus = focus.lerp(goal, t)
	var want_d: float = override_distance if override_distance != null else distance
	_dist = lerpf(_dist, want_d, t)
	var p := deg_to_rad(pitch_deg)
	var look := focus + Vector3(0, look_height, 0)
	camera.global_position = look + Vector3(0, sin(p), cos(p)) * _dist
	camera.look_at(look, Vector3.UP)
	# tilt-shift: keep a band around the heroine sharp, blur fore- and background
	_attrs.dof_blur_far_distance = _dist + 3.0
	_attrs.dof_blur_far_transition = _dist * 0.55
	_attrs.dof_blur_near_distance = _dist * 0.72
	_attrs.dof_blur_near_transition = _dist * 0.18
