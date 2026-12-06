@tool
extends CharacterBody3D
## 第一人称的“你”
##
## 没有角色模型，镜头就是你的眼睛：
##   鼠标看四周（点一下画面锁定鼠标，Esc 释放），WASD / 方向键走路，按住 Shift 跑起来，手柄也能用
##   走路时视线会随步伐轻轻起伏，上台阶时视线平滑升高，不会一顿一顿
##   按 R 自动散步：沿樱花大道来回走，视线跟着前进方向（录视频用）
## 有碰撞：楼、墙、树、台阶都挡得住，台阶和马路牙子能直接走上去，可活动范围外有空气墙。
## 上帝视角里会在你站的位置立一道光柱，方便找到自己。

enum Drive { MANUAL, AUTO }
const CONTROL_NAMES := ["手动", "自动散步"]

signal control_changed(text: String)

@export var walk_speed := 1.5
@export var run_speed := 4.2
## 加速度（米/秒²）
@export var accel := 9.0
## 能直接迈上去的台阶高度
@export var step_height := 0.42
@export var gravity := 20.0
## 眼睛离脚底的高度
@export var eye_height := 1.6
@export var mouse_sensitivity := 0.0022
## 走路时视线起伏的幅度（0 关掉）
@export var head_bob := 1.0
## 自动散步走到路线尽头停留多久
@export var idle_time := 3.5

var control := Drive.MANUAL
## 当前水平速度（米/秒）
var speed := 0.0
## 视线的水平朝向和俯仰（弧度）；yaw 0 = 朝北（-Z）
var yaw := 0.0
var pitch := 0.0
var moving := false
var sprinting := false
## 镜头导演：只在第一人称时响应键盘鼠标
var director: Node
## 自动散步的路线
var route := PackedVector3Array()
var distance := 0.0
var direction := 1.0

var _lengths := PackedFloat32Array()
var _total := 0.0
var _wait := 0.0
var _eye_y := 0.0
var _bob_phase := 0.0
var _bob_amount := 0.0
var _breath := 0.0
var _marker: MeshInstance3D
var _marker_mat: StandardMaterial3D


func _ready() -> void:
	_ensure_shape()
	floor_snap_length = step_height + 0.05
	floor_max_angle = deg_to_rad(48.0)
	floor_constant_speed = true
	floor_block_on_wall = true
	safe_margin = 0.02
	collision_mask = 1 | 2
	_eye_y = global_position.y + eye_height
	_build_marker()


func _ensure_shape() -> void:
	for c in get_children():
		if c is CollisionShape3D:
			return
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.3
	cap.height = 1.75
	cs.shape = cap
	cs.position = Vector3(0, 0.875, 0)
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


## 瞬移到路线上的某个距离（截图 / 调试用）
func jump_to(d: float) -> void:
	distance = clampf(d, 0.0, _total)
	var dir := _route_dir(distance) * direction
	teleport(_route_point(distance), atan2(-dir.x, -dir.z))


## 瞬移到任意位置，look_yaw 为视线朝向（弧度，0 = 朝北）
func teleport(pos: Vector3, look_yaw := INF) -> void:
	global_position = pos + Vector3(0, 0.05, 0)
	velocity = Vector3.ZERO
	speed = 0.0
	if look_yaw != INF:
		yaw = look_yaw
		pitch = 0.0
	_eye_y = global_position.y + eye_height


## 眼睛（镜头）的变换：位置带步伐起伏，朝向由 yaw / pitch 决定
func eye_transform() -> Transform3D:
	var bob := Vector3.ZERO
	var roll := 0.0
	if head_bob > 0.0:
		var s := sin(_bob_phase)
		bob.y = (absf(s) - 0.5) * 0.055 * _bob_amount * head_bob + sin(_breath) * 0.006
		bob += Basis(Vector3.UP, yaw).x * cos(_bob_phase) * 0.025 * _bob_amount * head_bob
		roll = cos(_bob_phase) * 0.006 * _bob_amount * head_bob
	var b := Basis.from_euler(Vector3(pitch, yaw, roll))
	return Transform3D(b, Vector3(global_position.x, _eye_y, global_position.z) + bob)


## 水平朝前的单位向量
func forward() -> Vector3:
	return Basis(Vector3.UP, yaw) * Vector3.FORWARD


## 上帝视角里显示的位置光柱；scale 随镜头距离放大，远远也能看见
func show_marker(on: bool, view_distance := 100.0) -> void:
	if _marker == null:
		return
	_marker.visible = on
	if on:
		var k := clampf(view_distance / 120.0, 0.6, 30.0)
		_marker.scale = Vector3(k, k, k)


# ---------------------------------------------------------------- 输入

func _active() -> bool:
	return director == null or not director.has_method("first_person_active") or director.first_person_active()


func _unhandled_input(event: InputEvent) -> void:
	if Engine.is_editor_hint() or not _active():
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var mm := event as InputEventMouseMotion
		yaw -= mm.relative.x * mouse_sensitivity
		pitch = clampf(pitch - mm.relative.y * mouse_sensitivity, deg_to_rad(-85.0), deg_to_rad(85.0))


# ---------------------------------------------------------------- 移动

func _physics_process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	var want := Vector3.ZERO
	if control == Drive.AUTO:
		want = _auto_velocity(delta)
		if want.length() > 0.1:
			var target := atan2(-want.x, -want.z)
			yaw = lerp_angle(yaw, target, 1.0 - exp(-delta * 1.6))
			pitch = lerpf(pitch, -0.04, 1.0 - exp(-delta * 1.0))
	elif _active():
		want = _input_velocity(delta)
	var hv := Vector3(velocity.x, 0.0, velocity.z)
	var rate := accel if want.length() > hv.length() else accel * 1.5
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
	if global_position.y < -20.0:
		teleport(Vector3(global_position.x, 1.0, global_position.z))
	var real := get_real_velocity()
	speed = Vector2(real.x, real.z).length()
	moving = speed > 0.3
	# 视线高度平滑跟随（上台阶不会一顿一顿）
	var eye_target := global_position.y + eye_height
	_eye_y = lerpf(_eye_y, eye_target, 1.0 - exp(-delta * (14.0 if eye_target > _eye_y else 20.0)))
	if absf(_eye_y - eye_target) > 1.5:
		_eye_y = eye_target
	# 步伐：每走 0.75 米左右一步
	_bob_amount = lerpf(_bob_amount, clampf(speed / walk_speed, 0.0, 1.6) if is_on_floor() else 0.0, 1.0 - exp(-delta * 6.0))
	_bob_phase += delta * speed / 0.75 * PI * 0.5
	_breath += delta * 1.4


func _input_velocity(delta: float) -> Vector3:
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
	# 手柄右摇杆看四周
	var look := Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
	if look.length() > 0.2:
		yaw -= look.x * delta * 2.4
		pitch = clampf(pitch - look.y * delta * 1.8, deg_to_rad(-85.0), deg_to_rad(85.0))
	var v := Vector2(ix, iz)
	sprinting = false
	if v.length() < 0.01:
		return Vector3.ZERO
	v = v.limit_length(1.0)
	var dir := Basis(Vector3.UP, yaw) * Vector3(v.x, 0.0, v.y)
	sprinting = (Input.is_physical_key_pressed(KEY_SHIFT) or Input.get_joy_axis(0, JOY_AXIS_TRIGGER_RIGHT) > 0.5) and v.y < 0.0
	return dir * (run_speed if sprinting else walk_speed)


## 自动散步：沿路线往前追一个点，走到头停一下再折返
func _auto_velocity(delta: float) -> Vector3:
	if route.size() < 2 or walk_speed <= 0.0:
		return Vector3.ZERO
	if _wait > 0.0:
		_wait -= delta
		return Vector3.ZERO
	var on_route := _route_point(distance)
	var off := Vector3(on_route.x - global_position.x, 0.0, on_route.z - global_position.z)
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
	var probe := motion.normalized() * maxf(motion.length(), 0.14)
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


# ---------------------------------------------------------------- 上帝视角里的位置光柱

func _build_marker() -> void:
	if _marker:
		return
	_marker = MeshInstance3D.new()
	_marker.name = "Marker"
	var mesh := ArrayMesh.new()
	var beam := CylinderMesh.new()
	beam.top_radius = 0.18
	beam.bottom_radius = 0.35
	beam.height = 14.0
	beam.radial_segments = 12
	beam.cap_top = false
	beam.cap_bottom = false
	var ring := TorusMesh.new()
	ring.inner_radius = 1.1
	ring.outer_radius = 1.45
	ring.rings = 24
	var a := beam.get_mesh_arrays()
	var verts: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	for i in verts.size():
		verts[i].y += 7.0
	a[Mesh.ARRAY_VERTEX] = verts
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	var r := ring.get_mesh_arrays()
	var rv: PackedVector3Array = r[Mesh.ARRAY_VERTEX]
	for i in rv.size():
		rv[i] = Vector3(rv[i].x, rv[i].y * 0.15 + 0.1, rv[i].z)
	r[Mesh.ARRAY_VERTEX] = rv
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, r)
	_marker_mat = StandardMaterial3D.new()
	_marker_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_marker_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_marker_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_marker_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_marker_mat.no_depth_test = false
	_marker_mat.albedo_color = Color(1.0, 0.62, 0.78, 0.85)
	_marker_mat.disable_fog = true
	mesh.surface_set_material(0, _marker_mat)
	mesh.surface_set_material(1, _marker_mat)
	_marker.mesh = mesh
	_marker.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_marker.visible = false
	add_child(_marker)
