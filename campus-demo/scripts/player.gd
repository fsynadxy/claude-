@tool
extends CharacterBody3D
## 可操控的角色
##
## 两种控制方式：
##   手动：WASD / 方向键 / 手柄左摇杆走路（方向相对镜头），按住 Shift 小跑
##   自动：沿 route 来回散步，走到头停一会儿再往回走（按 R 切换，录屏时用 --auto）
## 有碰撞：撞到墙会顺着墙滑开，能走上台阶和缓坡，围墙外有空气墙。
## 角色立绘放在 ModelSlot 下面（sprite_character.gd）；ModelSlot 是空的就显示占位小人。
## 立绘通过 move_dir / moving / speed / wait_left() 读取状态。

enum Drive { MANUAL, AUTO }
const CONTROL_NAMES := ["手动操控", "自动散步"]

signal control_changed(text: String)

@export var walk_speed := 1.25
@export var run_speed := 2.9
## 加速度（米/秒²），越大起步和停下越干脆
@export var accel := 8.0
## 能直接迈上去的台阶高度
@export var step_height := 0.42
@export var gravity := 20.0
## 自动散步时走到路线尽头停留多久
@export var idle_time := 3.5

var control := Drive.MANUAL
## 当前水平速度（米/秒），立绘按它调节走路动画快慢，脚步不会打滑
var speed := 0.0
## 当前朝向（水平单位向量）
var move_dir := Vector3.RIGHT
var moving := false
## 镜头导演：提供“相对镜头”的方向，以及当前是否该响应键盘
var director: Node
## 自动散步的路线
var route := PackedVector3Array()
var distance := 0.0
var direction := 1.0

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
	_ensure_shape()
	floor_snap_length = step_height + 0.05
	floor_max_angle = deg_to_rad(48.0)
	floor_constant_speed = true
	floor_block_on_wall = true
	safe_margin = 0.02
	_build_placeholder()
	var slot := get_node_or_null("ModelSlot")
	if slot and slot.get_child_count() > 0:
		_placeholder.visible = false


func _ensure_shape() -> void:
	for c in get_children():
		if c is CollisionShape3D:
			return
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.24
	cap.height = 1.5
	cs.shape = cap
	cs.position = Vector3(0, 0.75, 0)
	add_child(cs)


# ---------------------------------------------------------------- 对外接口

func set_route(r: PackedVector3Array) -> void:
	route = r
	_lengths.clear()
	_total = 0.0
	for i in route.size() - 1:
		var l := route[i].distance_to(route[i + 1])
		_lengths.append(l)
		_total += l
	distance = clampf(distance, 0.0, _total)


func set_control(c: int) -> void:
	control = clampi(c, 0, 1) as Drive
	if control == Drive.AUTO:
		distance = _closest_distance(global_position)
		_wait = 0.0
	control_changed.emit(CONTROL_NAMES[control])


func toggle_control() -> void:
	set_control(Drive.AUTO if control == Drive.MANUAL else Drive.MANUAL)


## 还要停留多久（秒）；没在停留时为 0
func wait_left() -> float:
	return maxf(_wait, 0.0) if control == Drive.AUTO else 0.0


## 瞬移到路线上的某个距离（截图 / 调试用）
func jump_to(d: float) -> void:
	distance = clampf(d, 0.0, _total)
	var p := _route_point(distance)
	teleport(p, _route_dir(distance) * direction)


## 瞬移到任意位置，face 为朝向
func teleport(pos: Vector3, face := Vector3.ZERO) -> void:
	global_position = pos + Vector3(0, 0.05, 0)
	velocity = Vector3.ZERO
	speed = 0.0
	if face.length() > 0.01:
		move_dir = Vector3(face.x, 0.0, face.z).normalized()
		rotation.y = atan2(move_dir.x, move_dir.z)


# ---------------------------------------------------------------- 移动

func _physics_process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	var want := Vector3.ZERO
	if control == Drive.AUTO:
		want = _auto_velocity(delta)
	else:
		want = _input_velocity()
	var hv := Vector3(velocity.x, 0.0, velocity.z)
	var rate := accel if want.length() > hv.length() else accel * 1.4
	hv = hv.move_toward(want, rate * delta)
	if is_on_floor():
		velocity.y = 0.0
	else:
		velocity.y -= gravity * delta
	velocity.x = hv.x
	velocity.z = hv.z
	if is_on_floor() and hv.length() > 0.05:
		_try_step(hv * delta)
	move_and_slide()
	# 掉出地图（理论上不会发生）就拉回地面
	if global_position.y < -20.0:
		teleport(Vector3(global_position.x, 1.0, global_position.z))
	var real := Vector3(get_real_velocity().x, 0.0, get_real_velocity().z)
	speed = real.length()
	moving = speed > 0.25
	if hv.length() > 0.2:
		move_dir = hv.normalized()
	rotation.y = lerp_angle(rotation.y, atan2(move_dir.x, move_dir.z), 1.0 - exp(-delta * 10.0))


func _process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	_animate(delta)


func _input_velocity() -> Vector3:
	if director and director.has_method("accepts_player_input") and not director.accepts_player_input():
		return Vector3.ZERO
	var ix := 0.0
	var iz := 0.0
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT):
		ix += 1.0
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT):
		ix -= 1.0
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN):
		iz += 1.0
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP):
		iz -= 1.0
	var stick := Vector2(Input.get_joy_axis(0, JOY_AXIS_LEFT_X), Input.get_joy_axis(0, JOY_AXIS_LEFT_Y))
	if stick.length() > 0.2:
		ix += stick.x
		iz += stick.y
	var v := Vector2(ix, iz)
	if v.length() < 0.01:
		return Vector3.ZERO
	v = v.limit_length(1.0)
	var yaw := 0.0
	if director and director.has_method("control_yaw"):
		yaw = director.control_yaw()
	var dir := Basis(Vector3.UP, yaw) * Vector3(v.x, 0.0, v.y)
	var run := Input.is_physical_key_pressed(KEY_SHIFT) or Input.get_joy_axis(0, JOY_AXIS_TRIGGER_RIGHT) > 0.5
	return dir * (run_speed if run else walk_speed)


## 自动散步：沿路线往前追一个点，走到头停一下再折返
func _auto_velocity(delta: float) -> Vector3:
	if route.size() < 2 or walk_speed <= 0.0:
		return Vector3.ZERO
	if _wait > 0.0:
		_wait -= delta
		return Vector3.ZERO
	var on_route := _route_point(distance)
	var off := Vector3(on_route.x - global_position.x, 0.0, on_route.z - global_position.z)
	# 离路线比较远时先走回去
	if off.length() > 1.2:
		return off.normalized() * walk_speed
	distance += walk_speed * delta * direction
	if distance >= _total:
		distance = _total
		direction = -1.0
		_wait = idle_time
	elif distance <= 0.0:
		distance = 0.0
		direction = 1.0
		_wait = idle_time
	var target := _route_point(distance + direction * 0.6)
	var to := Vector3(target.x - global_position.x, 0.0, target.z - global_position.z)
	if to.length() < 0.05:
		return Vector3.ZERO
	return to.normalized() * walk_speed


## 迈台阶：水平方向被挡住时，试试先抬高 step_height 再往前走，能落到台面上就直接上去
func _try_step(motion: Vector3) -> void:
	var probe := motion.normalized() * maxf(motion.length(), 0.12)
	var hit := KinematicCollision3D.new()
	if not test_move(global_transform, probe, hit):
		return
	if absf(hit.get_normal().y) > 0.6:
		return
	var up := Vector3.UP * step_height
	if test_move(global_transform, up):
		return
	var raised := global_transform.translated(up)
	if test_move(raised, probe):
		return
	var down := KinematicCollision3D.new()
	var ahead := raised.translated(probe)
	if test_move(ahead, -up * 1.05, down) and down.get_normal().y > 0.7:
		var rise := up.y + down.get_travel().y
		if rise > 0.02:
			global_position.y += rise + 0.01


func _route_point(d: float) -> Vector3:
	if route.size() < 2:
		return global_position
	d = clampf(d, 0.0, _total)
	for i in route.size() - 1:
		var seg := _lengths[i]
		if d <= seg or i == route.size() - 2:
			return route[i].lerp(route[i + 1], clampf(d / maxf(seg, 0.001), 0.0, 1.0))
		d -= seg
	return route[route.size() - 1]


func _route_dir(d: float) -> Vector3:
	var a := _route_point(d - 0.5)
	var b := _route_point(d + 0.5)
	return (b - a).normalized() if a.distance_to(b) > 0.001 else Vector3.RIGHT


func _closest_distance(p: Vector3) -> float:
	var best := 0.0
	var best_d := INF
	var acc := 0.0
	for i in route.size() - 1:
		var a := route[i]
		var b := route[i + 1]
		var ab := b - a
		var t := clampf((p - a).dot(ab) / maxf(ab.length_squared(), 0.0001), 0.0, 1.0)
		var q := a + ab * t
		var dd := Vector2(q.x - p.x, q.z - p.z).length()
		if dd < best_d:
			best_d = dd
			best = acc + _lengths[i] * t
		acc += _lengths[i]
	return best


# ---------------------------------------------------------------- 占位小人的走路摆臂

func _animate(delta: float) -> void:
	if _body == null or not _placeholder.visible:
		return
	_swing = lerpf(_swing, 1.0 if moving else 0.0, 1.0 - exp(-delta * 6.0))
	_phase += delta * maxf(speed, 0.6) * 4.8 * maxf(_swing, 0.05)
	var s := sin(_phase)
	for i in _legs.size():
		_legs[i].rotation.x = s * 0.42 * _swing * (1.0 if i == 0 else -1.0)
	for i in _arms.size():
		_arms[i].rotation.x = -s * 0.32 * _swing * (1.0 if i == 0 else -1.0)
	_body.position.y = absf(cos(_phase)) * 0.03 * _swing
	_body.rotation.y = s * 0.05 * _swing


# ---------------------------------------------------------------- 占位小人（水手服）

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
