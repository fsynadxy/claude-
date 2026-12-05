@tool
extends Node3D
## 散步的占位人偶
##
## 沿 route 来回走（走到头停一下、转身、再走回来）。
## 等你有了自己的角色：把模型（.glb / .vrm 导入后的场景）拖到 Walker/ModelSlot 下面，
## 让模型面朝 +Z、脚底在 y = 0，占位人偶就会自动隐藏。
## 如果模型带走路动画，可以在 _animate() 里改成播放 AnimationPlayer。

@export var speed := 1.25
@export var idle_time := 3.5

var route := PackedVector3Array()
var distance := 0.0
var direction := 1.0
var move_dir := Vector3.RIGHT
var moving := false

var _lengths := PackedFloat32Array()
var _total := 0.0
var _wait := 0.0
var _phase := 0.0
var _swing := 0.0
var _placeholder: Node3D
var _body: Node3D
var _legs: Array[Node3D] = []
var _arms: Array[Node3D] = []


func _ready() -> void:
	_build_placeholder()
	var slot := get_node_or_null("ModelSlot")
	if slot and slot.get_child_count() > 0:
		_placeholder.visible = false


func set_route(r: PackedVector3Array) -> void:
	route = r
	_lengths.clear()
	_total = 0.0
	for i in route.size() - 1:
		var l := route[i].distance_to(route[i + 1])
		_lengths.append(l)
		_total += l
	distance = clampf(distance, 0.0, _total)
	_place(1.0, true)


## 还要停留多久（秒）；没在停留时为 0。角色可以据此提前开始转身
func wait_left() -> float:
	return maxf(_wait, 0.0)


## 直接跳到路线上的某个距离（截图 / 调试用）
func jump_to(d: float) -> void:
	distance = clampf(d, 0.0, _total)
	_place(1.0, true)


func _process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	if route.size() >= 2 and speed > 0.0:
		_advance(delta)
	else:
		moving = false
	_animate(delta)


func _advance(delta: float) -> void:
	if _wait > 0.0:
		_wait -= delta
		moving = false
		_place(delta, false)
		return
	moving = true
	distance += speed * delta * direction
	if distance >= _total:
		distance = _total
		direction = -1.0
		_wait = idle_time
	elif distance <= 0.0:
		distance = 0.0
		direction = 1.0
		_wait = idle_time
	_place(delta, false)


func _place(delta: float, snap: bool) -> void:
	if route.size() < 2:
		return
	var d := distance
	for i in route.size() - 1:
		var seg := _lengths[i]
		if d <= seg or i == route.size() - 2:
			var a := route[i]
			var b := route[i + 1]
			position = a.lerp(b, clampf(d / maxf(seg, 0.001), 0.0, 1.0))
			move_dir = (b - a).normalized() * direction
			break
		d -= seg
	var target_yaw := atan2(move_dir.x, move_dir.z)
	if snap:
		rotation.y = target_yaw
	else:
		rotation.y = lerp_angle(rotation.y, target_yaw, 1.0 - exp(-delta * 4.0))


func _animate(delta: float) -> void:
	if _body == null:
		return
	_swing = lerpf(_swing, 1.0 if moving else 0.0, 1.0 - exp(-delta * 6.0))
	_phase += delta * speed * 4.8 * maxf(_swing, 0.05)
	var s := sin(_phase)
	for i in _legs.size():
		_legs[i].rotation.x = s * 0.42 * _swing * (1.0 if i == 0 else -1.0)
	for i in _arms.size():
		_arms[i].rotation.x = -s * 0.32 * _swing * (1.0 if i == 0 else -1.0)
	_body.position.y = absf(cos(_phase)) * 0.03 * _swing
	_body.rotation.y = s * 0.05 * _swing


# ---------------------------------------------------------------- 占位人偶（水手服小人）

func _build_placeholder() -> void:
	if _placeholder:
		_placeholder.queue_free()
	_legs.clear()
	_arms.clear()
	_placeholder = Node3D.new()
	_placeholder.name = "Placeholder"
	_placeholder.scale = Vector3.ONE * 0.93
	add_child(_placeholder)
	var skin := _mat(Color("f3e6dc"), 0.6)
	var top := _mat(Color("f4f2ee"), 0.7)
	var navy := _mat(Color("27304d"), 0.75)
	var hair := _mat(Color("3a2a28"), 0.5)
	var ribbon := _mat(Color("c0394b"), 0.5)
	var shoe := _mat(Color("2a2220"), 0.4)
	_body = Node3D.new()
	_placeholder.add_child(_body)
	_part(_body, _capsule(0.15, 0.56), Vector3(0, 1.2, 0), top)
	_part(_body, _box(Vector3(0.3, 0.035, 0.24)), Vector3(0, 1.46, -0.01), navy)
	_part(_body, _box(Vector3(0.3, 0.2, 0.025)), Vector3(0, 1.37, -0.15), navy)
	_part(_body, _box(Vector3(0.09, 0.06, 0.03)), Vector3(0, 1.33, 0.15), ribbon)
	_part(_body, _sphere(0.115), Vector3(0, 1.6, 0), skin)
	_part(_body, _sphere(0.128), Vector3(0, 1.63, -0.025), hair)
	_part(_body, _box(Vector3(0.2, 0.26, 0.06)), Vector3(0, 1.5, -0.1), hair)
	_part(_body, _cone(0.13, 0.27, 0.36), Vector3(0, 0.86, 0), navy)
	for sx in [-0.075, 0.075]:
		var pivot := Node3D.new()
		pivot.position = Vector3(sx, 0.86, 0)
		_body.add_child(pivot)
		_part(pivot, _capsule(0.055, 0.8), Vector3(0, -0.42, 0), skin)
		_part(pivot, _box(Vector3(0.09, 0.07, 0.2)), Vector3(0, -0.8, 0.04), shoe)
		_legs.append(pivot)
	for sx in [-0.2, 0.2]:
		var pivot := Node3D.new()
		pivot.position = Vector3(sx, 1.42, 0)
		_body.add_child(pivot)
		_part(pivot, _capsule(0.042, 0.58), Vector3(0, -0.29, 0), top)
		_part(pivot, _sphere(0.045), Vector3(0, -0.6, 0), skin)
		_arms.append(pivot)


func _mat(c: Color, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	return m


func _part(parent: Node3D, mesh: Mesh, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _capsule(r: float, h: float) -> CapsuleMesh:
	var c := CapsuleMesh.new()
	c.radius = r
	c.height = h
	return c


func _sphere(r: float) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 2.0
	return s


func _box(size: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = size
	return b


func _cone(top_r: float, bottom_r: float, h: float) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = top_r
	c.bottom_radius = bottom_r
	c.height = h
	return c
