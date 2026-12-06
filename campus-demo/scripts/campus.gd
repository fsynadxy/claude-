@tool
extends Node3D
## 校园生成器
##
## 在 _ready() 里用代码把整个校园搭出来；编辑器里打开 main.tscn 也会生成，
## 可以直接在编辑器视口里转着看。生成出来的节点不会存进场景文件。
## 坐标约定：+X 东，-Z 北（跟拍镜头默认朝北看），单位米，地面 y = 0。
##
## 布局（俯视，上北下南）：
##   北楼(特别教室楼) ── 连廊 ── 主教学楼(中央钟楼) ── 风雨连廊 ── 体育馆
##   操场(跑道/球门/看台)            广场(花坛/旗杆/车棚)        自动贩卖机
##   ════════════════ 樱花大道（散步路线）═══════════════════════════
##   校门 ← 马路(斑马线/电线杆) ← 民居小路

const Mats := preload("res://scripts/mats.gd")
const MeshKit := preload("res://scripts/mesh_kit.gd")
const School := preload("res://scripts/build/school.gd")
const Props := preload("res://scripts/build/props.gd")
const Trees := preload("res://scripts/build/trees.gd")
const City := preload("res://scripts/build/city.gd")

const SCHOOL_NAME := "星见坂学园"
## Blender 建的精细模型（tools/blender/build_school.py 生成）
const MAIN_GLB := "res://models/main_building.glb"
const NORTH_GLB := "res://models/north_building.glb"

## 主楼和北楼用 Blender 精细模型（关掉则用代码生成的简化版）
@export var use_blender_models := true
@export var build_trees := true
@export var build_town := true
## 校园外的大都市（路网、几万栋楼、车流、远山）
@export var build_city := true
## 在检查器里勾一下就会重新生成
@export var regenerate := false:
	set(v):
		if v and is_inside_tree():
			build()

## 自动散步的路线（给 Player 用）
var route := PackedVector3Array()
## 所有夜间灯光（给 DayNight 控制）
var lamp_lights: Array[OmniLight3D] = []
var clock_hour: Node3D
var clock_minute: Node3D
## 巡游镜头的机位
var shots: Array = []

var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	build()


func build() -> void:
	for c in get_children():
		remove_child(c)
		c.queue_free()
	lamp_lights.clear()
	_rng.seed = 20261205
	_ground()
	_main_building()
	_north_building()
	_gym()
	_field()
	_gate_and_street()
	if build_town:
		_town()
	_promenade_props()
	if build_trees:
		_trees()
	_distant()
	_route_and_shots()
	if not Engine.is_editor_hint():
		_build_collision()


# ---------------------------------------------------------------- 工具

func _add(kit: MeshKit, node_name: String, shadows := true) -> MeshInstance3D:
	var mi := kit.build(node_name)
	if not shadows:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	return mi


func _light(pos: Vector3, color: Color, energy: float, light_range: float) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = color
	l.light_energy = energy
	l.omni_range = light_range
	l.light_volumetric_fog_energy = 1.6
	l.light_specular = 0.6
	l.distance_fade_enabled = true
	l.distance_fade_begin = 80.0
	l.distance_fade_length = 30.0
	l.set_meta("base_energy", energy)
	l.visible = false
	add_child(l)
	lamp_lights.append(l)
	return l


func _label(text: String, pos: Vector3, yaw: float, font_size: int, font: Font, color: Color) -> Label3D:
	var l := Label3D.new()
	l.text = text
	l.font = font
	l.font_size = font_size
	l.pixel_size = 0.01
	l.modulate = color
	l.outline_size = 0
	l.shaded = true
	l.double_sided = false
	l.alpha_cut = Label3D.ALPHA_CUT_DISCARD
	l.position = pos
	l.rotation.y = yaw
	add_child(l)
	return l


# ---------------------------------------------------------------- 地面

func _ground() -> void:
	var kit := MeshKit.new()
	# 校园和小镇的草地（外面是城市地面，见 city.gd）
	var h := City.HOLE
	kit.face(Mats.m("grass"), PackedVector3Array([
		Vector3(h.position.x, 0, h.position.y), Vector3(h.end.x, 0, h.position.y),
		Vector3(h.end.x, 0, h.end.y), Vector3(h.position.x, 0, h.end.y),
	]), Vector3.UP)
	# 樱花大道（散步的主路）+ 路缘石
	kit.box(Mats.m("paving"), Vector3(-26.5, 0.03, 0), Vector3(277.0, 0.06, 6.0), Color.WHITE, true)
	for sz in [-1.0, 1.0]:
		kit.box(Mats.m("concrete"), Vector3(-26.5, 0.06, sz * 3.08), Vector3(277.0, 0.12, 0.16), Color.WHITE, true)
	# 主楼前广场、体育馆前广场、中庭
	kit.box(Mats.m("paving_plaza"), Vector3(0, 0.025, -9.5), Vector3(70.0, 0.05, 13.0), Color.WHITE, true)
	kit.box(Mats.m("paving_plaza"), Vector3(73.0, 0.025, -10.0), Vector3(34.0, 0.05, 14.0), Color.WHITE, true)
	kit.box(Mats.m("paving_plaza"), Vector3(-6.0, 0.02, -35.5), Vector3(90.0, 0.04, 15.0), Color.WHITE, true)
	_add(kit, "Ground", false)


# ---------------------------------------------------------------- 建筑

## 摆放一个 glb 模型，并按材质名换成 Mats 里的程序化材质（墙面污渍、铺装砖缝、夜间发光等）
func _place_model(path: String, pos: Vector3) -> Node3D:
	var ps := load(path) as PackedScene
	if ps == null:
		return null
	var inst := ps.instantiate() as Node3D
	inst.position = pos
	add_child(inst)
	_apply_mats(inst)
	return inst


func _apply_mats(n: Node) -> void:
	var mi := n as MeshInstance3D
	if mi and mi.mesh:
		for i in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(i)
			if m and Mats.has(m.resource_name):
				mi.set_surface_override_material(i, Mats.m(m.resource_name))
	for c in n.get_children():
		_apply_mats(c)


func _use_glb(path: String) -> bool:
	return use_blender_models and ResourceLoader.exists(path)


func _main_building() -> void:
	if _use_glb(MAIN_GLB):
		_place_model(MAIN_GLB, Vector3(0, 0, -22))
		_clock(Vector3(0, 4 * School.FH + 2.6, -22 + 8.0 + 0.25))
		_label(SCHOOL_NAME, Vector3(0, 3.25, -22 + 8.0 + 3.24), 0.0, 24, Mats.cjk_font(), Color("e3cc94"))
		var bk2 := MeshKit.new()
		bk2.push_at(Vector3(-24, 0, -28))
		School.bridge(bk2, 15.0, 3.6, School.FH, _rng)
		bk2.pop()
		_add(bk2, "Bridge")
		return
	var kit := MeshKit.new()
	kit.push_at(Vector3(0, 0, -22))
	School.block(kit, {
		"L": 88.0, "D": 12.0, "floors": 4, "bay": 8.0, "wall": "wall_cream",
		"balcony_front": true, "skip_front": [[-4.0, 4.0]], "roof_fence": true,
		"seed": 11, "lit": 0.55, "penthouse_x": 30.0, "tank_x": -38.0, "ac_units": 6,
	})
	var info := School.clock_tower(kit, 8.0, -6.5, 4 * School.FH, _rng)
	var clock_pos: Vector3 = kit.xf * info["clock"]
	var sign_pos: Vector3 = kit.xf * info["sign"]
	kit.pop()
	_add(kit, "MainBuilding")
	_clock(clock_pos)
	_label(SCHOOL_NAME, sign_pos + Vector3(0, 0, 0.02), 0.0, 24, Mats.cjk_font(), Color("e3cc94"))
	# 二层连廊：主楼背面 ↔ 北楼正面
	var bk := MeshKit.new()
	bk.push_at(Vector3(-24, 0, -28))
	School.bridge(bk, 15.0, 3.6, School.FH, _rng)
	bk.pop()
	_add(bk, "Bridge")


func _clock(pos: Vector3) -> void:
	var face := MeshInstance3D.new()
	face.name = "ClockFace"
	var q := QuadMesh.new()
	q.size = Vector2(2.9, 2.9)
	face.mesh = q
	face.material_override = Mats.m("clock")
	face.position = pos
	add_child(face)
	clock_hour = _hand(pos + Vector3(0, 0, 0.04), 0.78, 0.1)
	clock_minute = _hand(pos + Vector3(0, 0, 0.08), 1.12, 0.065)


func _hand(pos: Vector3, length: float, width: float) -> Node3D:
	var pivot := Node3D.new()
	pivot.position = pos
	add_child(pivot)
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = Vector3(width, length, 0.03)
	mi.mesh = b
	mi.position = Vector3(0, length * 0.4, 0)
	mi.material_override = Mats.m("iron")
	pivot.add_child(mi)
	return pivot


func _north_building() -> void:
	if _use_glb(NORTH_GLB):
		_place_model(NORTH_GLB, Vector3(-6, 0, -48))
		return
	var kit := MeshKit.new()
	kit.push_at(Vector3(-6, 0, -48))
	School.block(kit, {
		"L": 64.0, "D": 10.0, "floors": 3, "bay": 8.0, "wall": "wall_white",
		"seed": 23, "lit": 0.4, "penthouse_x": -22.0, "tank_x": 24.0, "ac_units": 4,
	})
	kit.pop()
	_add(kit, "NorthBuilding")


func _gym() -> void:
	var kit := MeshKit.new()
	kit.push_at(Vector3(73, 0, -32))
	var info := School.gym(kit, 30.0, 30.0, _rng)
	var sign_pos: Vector3 = kit.xf * info["sign"]
	kit.pop()
	School.covered_walk(kit, Vector3(44, 0, -19.6), Vector3(58, 0, -19.6), 3.0, 3.0)
	var l1 := Props.vending(kit, Vector3(61.0, 0.05, -16.45), 0.0, Color("e9ecef"))
	var l2 := Props.vending(kit, Vector3(62.1, 0.05, -16.45), 0.0, Color("c63a3a"))
	_add(kit, "Gym")
	_label("体育馆", sign_pos, 0.0, 24, Mats.cjk_font(), Color("e3cc94"))
	_light((l1 + l2) * 0.5, Color("dff0ff"), 0.9, 5.0)


func _field() -> void:
	var kit := MeshKit.new()
	var c := Vector3(-106, 0, -45)
	kit.box(Mats.m("dirt"), Vector3(-106, 0.02, -45), Vector3(112.0, 0.04, 70.0), Color.WHITE, true)
	Props.stadium_ring(kit, Mats.m("track"), c, 52.0, 17.0, 23.6, 0.055)
	for i in 7:
		var r := 17.0 + i * 1.1
		Props.stadium_ring(kit, Mats.m("paint"), c, 52.0, r - 0.03, r + 0.03, 0.068)
	kit.box(Mats.m("paint"), c + Vector3(0, 0.05, 0), Vector3(0.1, 0.012, 34.0))
	Props.stadium_ring(kit, Mats.m("paint"), c, 0.0, 4.46, 4.54, 0.05, 20)
	Props.soccer_goal(kit, c + Vector3(-36.0, 0.04, 0), 0.0)
	Props.soccer_goal(kit, c + Vector3(36.0, 0.04, 0), PI)
	# 围网：南侧（挨着樱花大道）、东侧、北侧高防球网
	var post := Mats.m("post_green")
	var net := Mats.m("chainlink")
	School.fence_line(kit, Vector3(-162, 0, -9.6), Vector3(-50, 0, -9.6), 3.2, 3.0, post, net, 0.05)
	School.fence_line(kit, Vector3(-50, 0, -9.6), Vector3(-50, 0, -80), 3.2, 3.0, post, net, 0.05)
	School.fence_line(kit, Vector3(-162, 0, -80), Vector3(-50, 0, -80), 6.0, 4.0, post, net, 0.06)
	# 看台台阶
	for i in 3:
		kit.box(Mats.m("concrete"), Vector3(-106, 0.2 * (i + 1), -13.0 + i * 0.8), Vector3(40.0, 0.4 * (i + 1), 0.8))
	# 体育仓库
	kit.box(Mats.m("wall_gym"), Vector3(-58, 1.4, -74), Vector3(6.0, 2.8, 4.0))
	kit.box(Mats.m("metal_roof"), Vector3(-58, 2.88, -74), Vector3(6.4, 0.15, 4.4))
	kit.box(Mats.m("door"), Vector3(-58, 1.1, -71.98), Vector3(3.0, 2.2, 0.04))
	_add(kit, "Field")


func _gate_and_street() -> void:
	var kit := MeshKit.new()
	var info := Props.gate(kit, Vector3(-166.0, 0.0, 0.0), 8.0)
	Props.campus_wall(kit, Vector3(-166, 0, -5.2), Vector3(-166, 0, -92))
	Props.campus_wall(kit, Vector3(-166, 0, 5.2), Vector3(-166, 0, 30))
	Props.campus_wall(kit, Vector3(-166, 0, 30), Vector3(116, 0, 30))
	Props.campus_wall(kit, Vector3(-166, 0, -92), Vector3(116, 0, -92))
	Props.campus_wall(kit, Vector3(116, 0, -92), Vector3(116, 0, 30))
	# 校门外的马路：沥青、人行道、路缘石、斑马线、车道线
	var asphalt := Mats.m("asphalt")
	var walk := Mats.m("sidewalk")
	var paint := Mats.m("paint")
	var conc := Mats.m("concrete")
	# 马路只铺到校园范围的南北两头，再往外是城市地面着色器画的同一条干道
	var z0 := City.HOLE.position.y
	var z1 := City.HOLE.end.y
	var zc := (z0 + z1) * 0.5
	var zl := z1 - z0
	kit.box(asphalt, Vector3(-179.0, 0.015, zc), Vector3(18.0, 0.03, zl), Color.WHITE, true)
	kit.box(walk, Vector3(-168.0, 0.03, zc), Vector3(4.0, 0.06, zl), Color.WHITE, true)
	kit.box(walk, Vector3(-190.0, 0.03, zc), Vector3(4.0, 0.06, zl), Color.WHITE, true)
	for sx in [-170.1, -187.9]:
		kit.box(conc, Vector3(sx, 0.07, (z0 - 5.0) * 0.5), Vector3(0.2, 0.14, -z0 - 5.0))
		kit.box(conc, Vector3(sx, 0.07, (z1 + 5.0) * 0.5), Vector3(0.2, 0.14, z1 - 5.0))
	for i in 18:
		kit.box(paint, Vector3(-187.0 + i * 0.95, 0.036, 0.0), Vector3(0.45, 0.012, 4.5))
	for sx in [-187.2, -170.8]:
		kit.box(paint, Vector3(sx, 0.034, zc), Vector3(0.15, 0.012, zl))
	var zz := z0 + 1.0
	while zz < z1 - 1.0:
		if absf(zz) > 6.0:
			kit.box(paint, Vector3(-179.0, 0.034, zz), Vector3(0.15, 0.012, 3.0))
		zz += 6.0
	# 西侧小路
	kit.box(asphalt, Vector3(-226.0, 0.015, 0.0), Vector3(68.0, 0.03, 7.0), Color.WHITE, true)
	_add(kit, "GateAndStreet")
	var plate: Vector3 = info["plate"]
	var l := _label("星\n见\n坂\n学\n园", plate + Vector3(-0.006, 0, 0), -PI * 0.5, 32, Mats.serif_font(), Color("1d1b19"))
	l.line_spacing = -4.0
	for p in info["lamps"]:
		_light(p, Color("ffcf94"), 0.7, 6.0)
	# 电线杆和电线（二次元街景的灵魂）
	var pk := MeshKit.new()
	var prev: Array = []
	var zp := -85.0
	var idx := 0
	while zp <= 36.0:
		var r := Props.power_pole(pk, Vector3(-190.9, 0.06, zp), 10.5, 0.0, _rng, idx % 2 == 0)
		var wires: Array = r["wires"]
		if not prev.is_empty():
			for k in mini(prev.size(), wires.size()):
				Props.wire(pk, prev[k], wires[k], 0.45)
		prev = wires
		if idx % 2 == 0:
			_light(r["light"], Color("eaf2ff"), 1.6, 13.0)
		zp += 30.0
		idx += 1
	prev = []
	idx = 0
	var xp := -196.0
	while xp >= -262.0:
		var r := Props.power_pole(pk, Vector3(xp, 0.03, -4.1), 9.5, -PI * 0.5, _rng, idx % 2 == 1)
		var wires: Array = r["wires"]
		if not prev.is_empty():
			for k in mini(prev.size(), wires.size()):
				Props.wire(pk, prev[k], wires[k], 0.4)
		prev = wires
		if idx % 2 == 1:
			_light(r["light"], Color("eaf2ff"), 1.4, 12.0)
		xp -= 26.0
		idx += 1
	_add(pk, "PowerLines")


func _town() -> void:
	var kit := MeshKit.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 404
	# 马路西侧一排朝东的民居
	var z := -92.0
	while z < 20.0:
		if absf(z) < 11.0:
			z = 11.0
		Props.house(kit, Vector3(-200.0, 0.0, z + 4.0), PI * 0.5, rng)
		Props.block_wall(kit, Vector3(-193.6, 0.0, z), Vector3(-193.6, 0.0, z + 5.5), 1.2)
		z += rng.randf_range(11.5, 14.0)
	# 西侧小路两边的民居
	var x := -212.0
	while x > -262.0:
		Props.house(kit, Vector3(x, 0.0, -10.5), 0.0, rng)
		Props.house(kit, Vector3(x - 3.0, 0.0, 10.5), PI, rng)
		Props.block_wall(kit, Vector3(x - 4.5, 0.0, -4.7), Vector3(x + 1.5, 0.0, -4.7), 1.3)
		Props.block_wall(kit, Vector3(x - 7.5, 0.0, 4.7), Vector3(x - 1.5, 0.0, 4.7), 1.3)
		x -= rng.randf_range(11.0, 13.0)
	_add(kit, "Town")


# ---------------------------------------------------------------- 步道小品

func _promenade_props() -> void:
	var kit := MeshKit.new()
	# 路灯
	var x := -155.0
	while x <= 106.0:
		var hp := Props.street_lamp(kit, Vector3(x, 0.06, -3.7))
		_light(hp, Color("ffc98c"), 1.3, 11.0)
		x += 17.0
	# 长椅（面朝步道）
	for bx in [-146.5, -112.5, -78.5, -44.5, 23.5, 57.5, 91.5]:
		Props.bench(kit, Vector3(bx, 0.06, -4.35), 0.0)
	# 步道南侧的前景花带
	var fx := -150.0
	while fx < 100.0:
		Props.flower_bed(kit, Vector3(fx + 4.0, 0.0, 4.9), Vector2(8.0, 1.2), _rng)
		fx += 13.0
	# 主楼前：花坛、旗杆、车棚、绿篱
	Props.flower_bed(kit, Vector3(-18, 0.05, -10.5), Vector2(10.0, 3.2), _rng)
	Props.flower_bed(kit, Vector3(18, 0.05, -10.5), Vector2(10.0, 3.2), _rng)
	Props.bike_shed(kit, Vector3(32, 0.05, -12.8), 14.0, _rng)
	var flag := Props.flagpole(kit, Vector3(-9.5, 0.05, -12.0))
	Props.hedge_row(kit, Vector3(-43.5, 0.05, -15.2), Vector3(-26.0, 0.05, -15.2), 0.9, 0.9, _rng)
	Props.hedge_row(kit, Vector3(-60.0, 0.05, -15.2), Vector3(-47.0, 0.05, -15.2), 0.9, 0.9, _rng)
	Props.hedge_row(kit, Vector3(46.0, 0.05, -16.0), Vector3(56.0, 0.05, -16.0), 0.9, 0.9, _rng)
	Props.pool(kit, Vector3(49.0, 0.0, 18.0), _rng)
	_add(kit, "Props")
	_flag(flag)


func _flag(top: Vector3) -> void:
	var mi := MeshInstance3D.new()
	mi.name = "Flag"
	var q := QuadMesh.new()
	q.size = Vector2(1.8, 1.2)
	q.subdivide_width = 16
	q.subdivide_depth = 4
	mi.mesh = q
	mi.material_override = Mats.m("flag")
	mi.position = top + Vector3(0.95, -0.5, 0)
	add_child(mi)


# ---------------------------------------------------------------- 树

func _trees() -> void:
	var seed_value := 100
	# 樱花大道北侧
	var x := -150.0
	while x < 106.0:
		if absf(x) > 13.0:
			var p := Vector3(x + _rng.randf_range(-1.5, 1.5), 0.05, -6.3 + _rng.randf_range(-0.4, 0.4))
			add_child(Trees.tree(p, seed_value, "sakura", _rng.randf_range(0.95, 1.15)))
		seed_value += 1
		x += 12.5
	# 南侧（在跟拍镜头身后，巡游 / 自由镜头里能看到）
	x = -158.0
	while x < 104.0:
		if x < 28.0 or x > 74.0:
			add_child(Trees.tree(Vector3(x, 0.0, 17.0 + _rng.randf_range(-1.0, 1.0)), seed_value, "sakura", _rng.randf_range(1.0, 1.2)))
		seed_value += 1
		x += 16.0
	# 操场北侧、校门附近
	for i in 7:
		add_child(Trees.tree(Vector3(-155.0 + i * 17.0, 0.0, -86.0), seed_value, "sakura", 1.05))
		seed_value += 1
	add_child(Trees.tree(Vector3(-160.0, 0.0, 9.0), seed_value, "sakura", 1.1))
	add_child(Trees.tree(Vector3(-160.0, 0.0, 22.0), seed_value + 1, "sakura", 1.0))
	seed_value += 2
	# 中庭、北楼背后、体育馆东侧的绿树
	add_child(Trees.tree(Vector3(-40.0, 0.0, -35.0), seed_value, "sakura", 1.25))
	add_child(Trees.tree(Vector3(18.0, 0.0, -35.5), seed_value + 1, "green", 1.0))
	add_child(Trees.tree(Vector3(36.0, 0.0, -36.5), seed_value + 2, "green", 0.9))
	seed_value += 3
	for i in 10:
		add_child(Trees.tree(Vector3(-42.0 + i * 8.5, 0.0, -60.0 - (i % 2) * 6.0), seed_value, "green", _rng.randf_range(0.9, 1.15)))
		seed_value += 1
	for i in 6:
		add_child(Trees.tree(Vector3(98.0 + (i % 2) * 7.0, 0.0, -48.0 + i * 9.0), seed_value, "green", _rng.randf_range(0.9, 1.1)))
		seed_value += 1


# ---------------------------------------------------------------- 远景

func _distant() -> void:
	if not build_city:
		return
	var city := City.new()
	city.make_collision = not Engine.is_editor_hint()
	var t0 := Time.get_ticks_msec()
	add_child(city.build(20261206))
	print("城市生成：%d 栋楼、%d 辆车、%d 盏灯、%d 棵树、%d 个碰撞体，用时 %d ms" % [
		city.stats["buildings"], city.stats["cars"], city.stats["lamps"], city.stats["trees"],
		city.stats["colliders"], Time.get_ticks_msec() - t0])


# ---------------------------------------------------------------- 碰撞

## 不参与碰撞的材质：树叶、花、电线、旗子、钟面、远景
const NO_COLLIDE := ["sakura", "leaf_green", "flower", "flower_bush", "wire", "flag", "clock", "hill", "lane_rope"]
## 可活动范围：城市里一大块街区（见 city.gd 的 WALK_RECT），出了这个范围有空气墙
const PLAY_AREA := City.WALK_RECT


## 给场景里的网格生成静态碰撞（按材质过滤），再围一圈空气墙
func _build_collision() -> void:
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(self, meshes)
	for mi in meshes:
		var faces := PackedVector3Array()
		var mesh := mi.mesh
		for i in mesh.get_surface_count():
			var mat := mi.get_surface_override_material(i)
			if mat == null:
				mat = mesh.surface_get_material(i)
			if mat and mat.resource_name in NO_COLLIDE:
				continue
			var arr := mesh.surface_get_arrays(i)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx = arr[Mesh.ARRAY_INDEX]
			if idx is PackedInt32Array and not (idx as PackedInt32Array).is_empty():
				for k in idx:
					faces.push_back(verts[k])
			else:
				faces.append_array(verts)
		if faces.is_empty():
			continue
		var shape := ConcavePolygonShape3D.new()
		shape.backface_collision = true
		shape.set_faces(faces)
		var body := StaticBody3D.new()
		body.name = "Collision"
		var cs := CollisionShape3D.new()
		cs.shape = shape
		body.add_child(cs)
		mi.add_child(body)
	# 空气墙
	var r := PLAY_AREA
	var walls := [
		[Vector3(r.position.x - 1.0, 50.0, r.get_center().y), Vector3(2.0, 100.0, r.size.y + 4.0)],
		[Vector3(r.end.x + 1.0, 50.0, r.get_center().y), Vector3(2.0, 100.0, r.size.y + 4.0)],
		[Vector3(r.get_center().x, 50.0, r.position.y - 1.0), Vector3(r.size.x + 4.0, 100.0, 2.0)],
		[Vector3(r.get_center().x, 50.0, r.end.y + 1.0), Vector3(r.size.x + 4.0, 100.0, 2.0)],
	]
	var wall_body := StaticBody3D.new()
	wall_body.name = "AirWalls"
	# 空气墙单独放在第 2 层：只挡人，不挡上帝视角的鼠标射线
	wall_body.collision_layer = 2
	wall_body.collision_mask = 0
	for w in walls:
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = w[1]
		cs.shape = bs
		cs.position = w[0]
		wall_body.add_child(cs)
	add_child(wall_body)


func _collect_meshes(n: Node, out: Array[MeshInstance3D]) -> void:
	if not n.get_meta("collide", true):
		return
	var mi := n as MeshInstance3D
	if mi and mi.mesh is ArrayMesh and mi.visible and mi.get_meta("collide", true):
		out.append(mi)
	for c in n.get_children():
		_collect_meshes(c, out)


# ---------------------------------------------------------------- 路线和机位

func _route_and_shots() -> void:
	route = PackedVector3Array([Vector3(-226.0, 0.06, 0.0), Vector3(108.0, 0.06, 0.0)])
	shots = [
		{"name": "樱花大道", "from": Vector3(-74, 0.9, 2.2), "to": Vector3(-60, 1.1, 2.0), "look_from": Vector3(-44, 2.3, -1.5), "look_to": Vector3(-30, 2.5, -1.5), "fov": 50.0},
		{"name": "教学楼", "from": Vector3(-30, 1.8, 7.0), "to": Vector3(-16, 2.0, 6.0), "look_from": Vector3(2, 9.0, -16.0), "look_to": Vector3(6, 9.5, -16.0), "fov": 55.0},
		{"name": "钟楼", "from": Vector3(9, 1.3, -5.5), "to": Vector3(4, 1.3, -6.5), "look_from": Vector3(0, 16.5, -14.0), "look_to": Vector3(0, 17.3, -14.0), "fov": 55.0},
		{"name": "天台", "from": Vector3(25, 16.5, -18.4), "to": Vector3(17, 16.5, -18.0), "look_from": Vector3(-20, 16.2, -17.6), "look_to": Vector3(-26, 16.0, -17.8), "fov": 58.0},
		{"name": "操场", "from": Vector3(-52, 9.5, -15.0), "to": Vector3(-64, 10.0, -14.0), "look_from": Vector3(-104, 0.0, -46.0), "look_to": Vector3(-112, 0.0, -47.0), "fov": 52.0},
		{"name": "阳台和窗", "from": Vector3(-22, 4.4, -10.6), "to": Vector3(-17, 4.8, -10.8), "look_from": Vector3(-17, 6.4, -16.0), "look_to": Vector3(-12, 6.6, -16.0), "fov": 55.0},
		{"name": "疏散楼梯", "from": Vector3(-58, 2.2, -14.0), "to": Vector3(-55, 3.2, -18.0), "look_from": Vector3(-45, 6.0, -22.0), "look_to": Vector3(-45, 7.0, -23.5), "fov": 52.0},
		{"name": "体育馆", "from": Vector3(50, 1.7, 1.5), "to": Vector3(59, 1.8, 0.5), "look_from": Vector3(73, 6.0, -17.0), "look_to": Vector3(75, 6.5, -17.0), "fov": 55.0},
		{"name": "泳池", "from": Vector3(38, 4.2, 4.0), "to": Vector3(50, 4.4, 4.5), "look_from": Vector3(48, 1.0, 18.0), "look_to": Vector3(56, 1.0, 18.0), "fov": 55.0},
		{"name": "校门外", "from": Vector3(-177, 1.6, -10.0), "to": Vector3(-178, 1.6, -5.0), "look_from": Vector3(-166, 1.9, 2.0), "look_to": Vector3(-166, 1.9, 0.5), "fov": 50.0},
		{"name": "俯瞰", "from": Vector3(-130, 58, 75), "to": Vector3(50, 58, 75), "look_from": Vector3(-50, 0.0, -30.0), "look_to": Vector3(30, 0.0, -30.0), "fov": 48.0},
		{"name": "天台远眺", "from": Vector3(2, 18.3, -27.5), "to": Vector3(16, 18.6, -27.5), "look_from": Vector3(-200, 90.0, -1200.0), "look_to": Vector3(-60, 95.0, -1200.0), "fov": 50.0},
		{"name": "高架电车", "from": Vector3(28, 13.0, -14.0), "to": Vector3(52, 13.0, -14.0), "look_from": Vector3(20, 6.0, 60.0), "look_to": Vector3(45, 6.0, 60.0), "fov": 52.0},
		{"name": "大街", "from": Vector3(-174, 1.7, -60.0), "to": Vector3(-176, 1.9, -82.0), "look_from": Vector3(-180, 40.0, -1100.0), "look_to": Vector3(-200, 50.0, -1100.0), "fov": 48.0},
		{"name": "城市上空", "from": Vector3(-500, 170, 400), "to": Vector3(-200, 190, 380), "look_from": Vector3(-150, 60.0, -900.0), "look_to": Vector3(50, 70.0, -900.0), "fov": 50.0},
	]
