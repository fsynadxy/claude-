@tool
extends RefCounted
## 大都市背景生成器（City）
##
## 校园外面一圈是规则路网的大城市，半径约 3.6 公里：
##   近处（760 米内）  一栋栋独栋住宅（坡屋顶）、小公寓、临街的商住楼，街角有招牌
##   中间（~1.9 公里） 5~16 层的公寓和写字楼，空地上是地面着色器画的成片民居屋顶
##   远处             零星的中高层，加上几个市中心的摩天楼群（北边 CBD 正好在教学楼背后）
## 另外还有：路上会跑的小车（夜里车灯拉出光带）、行道树和公园、路灯、楼顶闪烁的红色航空障碍灯、
## 远山。所有楼都是同一个单位立方体 / 圆柱的 MultiMesh 实例，窗格、阳台、玻璃幕墙、夜里亮灯
## 全部在 shaders/building.gdshader 里按实例参数画出来，几万栋楼也只有几百个 draw call。
## 路网参数（ORIGIN / PITCH / 路宽）和 shaders/city_ground.gdshader 里的要一致。

const Mats := preload("res://scripts/mats.gd")
const MeshKit := preload("res://scripts/mesh_kit.gd")

## 路网：南北向马路在 x = ORIGIN.x + i * PITCH.x，东西向在 z = ORIGIN.y + j * PITCH.y
const ORIGIN := Vector2(-179.0, 46.0)
const PITCH := Vector2(104.0, 78.0)
const LOCAL_HALF := 7.0
const ART_HALF := 13.0
const LOCAL_WALK := 3.0
const ART_WALK := 4.0
## 校园和小镇占的地方（外围道路内侧），城市地面在这里挖洞
const HOLE := Rect2(-276.0, -97.0, 402.0, 136.0)
const CENTER := Vector2(-75.0, -32.0)
const RADIUS := 3600.0
const DETAIL_RADIUS := 760.0
const TRAFFIC_RADIUS := 1380.0
const LAMP_RADIUS := 2700.0
const CHUNK := 640.0
## 市中心：[位置, 半径, 强度]
const HUBS := [
	[Vector2(-260.0, -1180.0), 520.0, 1.0],
	[Vector2(1300.0, -560.0), 400.0, 0.72],
	[Vector2(-1550.0, 620.0), 340.0, 0.55],
	[Vector2(650.0, 1350.0), 320.0, 0.45],
]

## 第一人称能走到的范围（再往外有空气墙）；这个范围里的楼、树、桥墩都有碰撞
const WALK_RECT := Rect2(-950.0, -760.0, 1800.0, 1480.0)

## 高架铁路：贴着校园南墙外面东西向穿过整座城市
const RAIL_Z := 34.5
const RAIL_Y := 7.6
const RAIL_HALF_LEN := 3400.0
## 铁路两边留出来不盖楼的走廊
const CORRIDORS := [Rect2(-3400.0, 28.0, 6800.0, 13.0)]

## Blender 建的地标：[模型, 大致位置（会对齐到街区中心）, 朝向（弧度）, 顶高]
const LANDMARKS := [
	["res://models/landmarks/crown_tower.glb", Vector2(-260.0, -1190.0), 0.0, 356.0],
	["res://models/landmarks/twist_tower.glb", Vector2(-50.0, -1100.0), 0.35, 288.0],
	["res://models/landmarks/twin_towers.glb", Vector2(-520.0, -1060.0), 0.0, 250.0],
	["res://models/landmarks/sky_tower.glb", Vector2(520.0, -1000.0), 0.5, 428.0],
]

const HOUSE_WALLS := ["e8dcc4", "efece4", "d9d4ca", "c9cfd2", "b9a48c", "e6d2b5", "d0c3b0", "a9b3b8", "f2efe8", "cdbfa6"]
const ROOF_COLORS := ["3f454d", "4a5866", "5b4a40", "7a4b3a", "3d4f4a", "62666b", "2f3a4a", "6e5a48"]
const APT_WALLS := ["e9e4d8", "d8d2c4", "c7c2b8", "efeae0", "bfb7aa", "d9cbb4", "b0aaa0", "c4b39a", "a89886", "dcd8d0", "9e7b65", "e3e6e8", "8d8f8c", "b89a7e", "6f7478"]
const OFFICE_WALLS := ["b8bcc0", "a7abb0", "cfd0cc", "8f959b", "c2bba8", "9da5ab", "d6d3cb", "7d848b", "5b6168", "8a6f5a", "a3b4bf", "484d53"]
const TOWER_WALLS := ["9aa3aa", "c8cdd0", "6f777e", "b5a993", "5d646b", "dfe2e3", "3e444b", "8c9aa6"]
const CAR_COLORS := ["f2f2f0", "f2f2f0", "e8e8e6", "1b1c1e", "1b1c1e", "9da2a7", "b9bcbf", "5d6166", "8c1f24", "23406e", "2d5a3d", "d8c9a0", "efc531"]

class Batch:
	var mesh: Mesh
	var mat: Material
	var data := PackedFloat32Array()
	var count := 0
	var vis_end := 0.0
	var shadows := true

	func add(xf: Transform3D, col: Color, cus: Color) -> void:
		var b := xf.basis
		var o := xf.origin
		data.append_array(PackedFloat32Array([
			b.x.x, b.y.x, b.z.x, o.x,
			b.x.y, b.y.y, b.z.y, o.y,
			b.x.z, b.y.z, b.z.z, o.z,
			col.r, col.g, col.b, col.a,
			cus.r, cus.g, cus.b, cus.a,
		]))
		count += 1


var rng := RandomNumberGenerator.new()
## 留给 Blender 地标塔的地块（这些街区不生成普通楼）
var reserved: Array[Rect2] = []
var stats := {"buildings": 0, "cars": 0, "lamps": 0, "trees": 0, "colliders": 0}
## 生成碰撞（编辑器里不需要）
var make_collision := true

var _batches := {}
## [Transform3D, Shape3D]
var _colliders: Array = []
var _walk_zone := WALK_RECT.grow(40.0)
var _meshes := {}
var _mats := {}
var _root: Node3D


# ---------------------------------------------------------------- 对外接口

func build(seed_value := 7) -> Node3D:
	rng.seed = seed_value
	_root = Node3D.new()
	_root.name = "City"
	_setup_resources()
	_root.set_meta("collide", false)
	_landmarks()
	_ground()
	_blocks()
	_traffic()
	_railway()
	_street_lamps()
	_street_trees()
	_flush()
	_collision()
	_mountains()
	return _root


static func line_x(i: int) -> float:
	return ORIGIN.x + i * PITCH.x


static func line_z(j: int) -> float:
	return ORIGIN.y + j * PITCH.y


static func art_x(i: int) -> bool:
	return posmod(i, 4) == 0


static func art_z(j: int) -> bool:
	return posmod(j, 4) == 2


static func half_x(i: int) -> float:
	return ART_HALF if art_x(i) else LOCAL_HALF


static func half_z(j: int) -> float:
	return ART_HALF if art_z(j) else LOCAL_HALF


## 市中心的影响力（0~1），越大楼越高
static func hub_factor(p: Vector2) -> float:
	var f := 0.0
	for h in HUBS:
		var c: Vector2 = h[0]
		var r: float = h[1]
		f = maxf(f, float(h[2]) * exp(-p.distance_squared_to(c) / (r * r)))
	return f


## 与 GLSL 里 hash12 相同的哈希（地面着色器和这里要对上，公园才会在同一个街区）
static func hash12(x: float, y: float) -> float:
	var p3 := Vector3(fposmod(x * 0.1031, 1.0), fposmod(y * 0.1031, 1.0), fposmod(x * 0.1031, 1.0))
	var d := p3.dot(Vector3(p3.y, p3.z, p3.x) + Vector3(33.33, 33.33, 33.33))
	p3 += Vector3(d, d, d)
	return fposmod((p3.x + p3.y) * p3.z, 1.0)


# ---------------------------------------------------------------- 资源

func _setup_resources() -> void:
	_meshes["box"] = _unit_box()
	_meshes["cyl"] = _unit_cyl()
	_meshes["gable"] = _unit_gable()
	_meshes["car"] = _car_mesh()
	_meshes["tree"] = _tree_mesh()
	_meshes["pole"] = _pole_mesh()
	_meshes["train"] = _train_mesh()
	var q := QuadMesh.new()
	q.size = Vector2.ONE
	_meshes["light"] = q
	var bshader := load("res://shaders/building.gdshader")
	_mats["box"] = _night(bshader, {})
	_mats["cyl"] = _night(bshader, {"round_mesh": true})
	_mats["gable"] = _night(bshader, {"roof_mesh": true})
	_mats["car"] = _night(load("res://shaders/car.gdshader"), {})
	_mats["train"] = _mats["car"]
	_mats["light"] = _night(load("res://shaders/city_lights.gdshader"), {})
	_mats["ground"] = _night(load("res://shaders/city_ground.gdshader"), {
		"origin": ORIGIN, "pitch": PITCH, "local_half": LOCAL_HALF, "art_half": ART_HALF,
		"local_walk": LOCAL_WALK, "art_walk": ART_WALK, "center": CENTER,
		"detail_radius": DETAIL_RADIUS, "traffic_radius": TRAFFIC_RADIUS,
	})


func _night(shader: Shader, params: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader
	for k in params:
		m.set_shader_parameter(k, params[k])
	Mats.night_shaders.append(m)
	return m


## 单位立方体：x、z 在 -0.5~0.5，y 在 0~1（底面中心是原点），不要底面
func _unit_box() -> ArrayMesh:
	var kit := MeshKit.new()
	kit.box(_dummy(), Vector3(0, 0.5, 0), Vector3.ONE, Color.WHITE, true)
	return kit.build().mesh


func _unit_cyl() -> ArrayMesh:
	var kit := MeshKit.new()
	kit.cyl(_dummy(), Vector3.ZERO, Vector3(0, 1, 0), 0.5, 0.5, 24, true)
	return kit.build().mesh


## 双坡屋顶：屋脊沿 x，y 0（檐口）~ 1（屋脊）
func _unit_gable() -> ArrayMesh:
	var kit := MeshKit.new()
	var m := _dummy()
	kit.face(m, PackedVector3Array([Vector3(-0.5, 0, 0.5), Vector3(0.5, 0, 0.5), Vector3(0.5, 1, 0), Vector3(-0.5, 1, 0)]), Vector3(0, 0.5, 1))
	kit.face(m, PackedVector3Array([Vector3(0.5, 0, -0.5), Vector3(-0.5, 0, -0.5), Vector3(-0.5, 1, 0), Vector3(0.5, 1, 0)]), Vector3(0, 0.5, -1))
	kit.face(m, PackedVector3Array([Vector3(0.5, 0, 0.5), Vector3(0.5, 0, -0.5), Vector3(0.5, 1, 0)]), Vector3.RIGHT)
	kit.face(m, PackedVector3Array([Vector3(-0.5, 0, -0.5), Vector3(-0.5, 0, 0.5), Vector3(-0.5, 1, 0)]), Vector3.LEFT)
	return kit.build().mesh


## 小汽车：车身 + 车舱 + 车灯，车头朝 +X；UV.x 标记部件给 car.gdshader 用
func _car_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_st_box(st, Vector3(0, 0.62, 0), Vector3(4.3, 0.72, 1.72), 0.0)
	_st_box(st, Vector3(-0.25, 1.24, 0), Vector3(2.3, 0.56, 1.56), 1.0)
	for sz in [-0.58, 0.58]:
		_st_box(st, Vector3(2.16, 0.74, sz), Vector3(0.04, 0.16, 0.34), 2.0)
		_st_box(st, Vector3(-2.16, 0.76, sz), Vector3(0.04, 0.16, 0.3), 3.0)
	return st.commit()


func _st_box(st: SurfaceTool, c: Vector3, s: Vector3, part: float) -> void:
	var h := s * 0.5
	var faces := [
		[Vector3.RIGHT, Vector3.FORWARD, Vector3.UP],
		[Vector3.LEFT, Vector3.BACK, Vector3.UP],
		[Vector3.UP, Vector3.RIGHT, Vector3.FORWARD],
		[Vector3.BACK, Vector3.RIGHT, Vector3.UP],
		[Vector3.FORWARD, Vector3.LEFT, Vector3.UP],
	]
	for f in faces:
		var n: Vector3 = f[0]
		var u: Vector3 = f[1]
		var v: Vector3 = f[2]
		var hn := absf(n.x) * h.x + absf(n.y) * h.y + absf(n.z) * h.z
		var hu := absf(u.x) * h.x + absf(u.y) * h.y + absf(u.z) * h.z
		var hv := absf(v.x) * h.x + absf(v.y) * h.y + absf(v.z) * h.z
		var q0 := c + n * hn - u * hu - v * hv
		var q1 := c + n * hn + u * hu - v * hv
		var q2 := c + n * hn + u * hu + v * hv
		var q3 := c + n * hn - u * hu + v * hv
		for p in [q0, q3, q2, q0, q2, q1]:
			st.set_normal(n)
			st.set_uv(Vector2(part, 0.0))
			st.set_color(Color.WHITE)
			st.add_vertex(p)


## 电车车厢：长 20 米，车头朝 +X。UV.x：0 车身 1 车窗玻璃（前后） 4 侧窗（夜里亮） 5 色带
func _train_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_st_box(st, Vector3(0, 2.15, 0), Vector3(19.6, 3.3, 2.9), 0.0)
	for sz in [-1.0, 1.0]:
		_st_box(st, Vector3(0, 2.25, sz * 1.455), Vector3(18.4, 0.95, 0.02), 4.0)
		_st_box(st, Vector3(0, 1.25, sz * 1.455), Vector3(19.4, 0.3, 0.02), 5.0)
	for sx in [-1.0, 1.0]:
		_st_box(st, Vector3(sx * 9.81, 2.5, 0), Vector3(0.04, 1.0, 2.2), 1.0)
	_st_box(st, Vector3(0, 3.9, 0), Vector3(18.0, 0.18, 2.2), 0.0)
	return st.commit()


## 路灯杆：灯臂朝 -X 伸出 1.3 米，灯头夜里发光（跟着校园路灯一起开关）
func _pole_mesh() -> ArrayMesh:
	var kit := MeshKit.new()
	var steel := Mats.m("post_gray")
	kit.cyl(steel, Vector3.ZERO, Vector3(0, 7.0, 0), 0.1, 0.07, 8, true)
	kit.cyl(steel, Vector3(0, 6.85, 0), Vector3(-1.35, 7.05, 0), 0.045, 0.04, 6, true)
	kit.box(steel, Vector3(-1.3, 6.98, 0), Vector3(0.62, 0.12, 0.3))
	kit.box(Mats.m("lamp_led"), Vector3(-1.3, 6.9, 0), Vector3(0.5, 0.04, 0.22))
	return kit.build().mesh


## 行道树：树干 + 两团树冠（实例颜色给树冠上色）
func _tree_mesh() -> ArrayMesh:
	var mesh := ArrayMesh.new()
	var kit := MeshKit.new()
	var bark := Mats.m("bark")
	kit.cyl(bark, Vector3.ZERO, Vector3(0, 2.6, 0), 0.16, 0.11, 6, false)
	var trunk: ArrayMesh = kit.build().mesh
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, trunk.surface_get_arrays(0))
	mesh.surface_set_material(0, bark)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var cols := PackedColorArray()
	for lump in [[Vector3(0, 4.1, 0), Vector3(2.1, 1.8, 2.1)], [Vector3(0.5, 5.2, 0.3), Vector3(1.5, 1.3, 1.5)]]:
		var sm := SphereMesh.new()
		sm.radial_segments = 10
		sm.rings = 6
		var a := sm.get_mesh_arrays()
		var sv: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var sn: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
		var si: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var c: Vector3 = lump[0]
		var s: Vector3 = lump[1]
		for k in si:
			var p := sv[k]
			# 一点点随机起伏，不那么像球
			var bump := 1.0 + 0.12 * sin(p.x * 9.0 + p.y * 7.0) * cos(p.z * 8.0)
			verts.push_back(c + p * s * bump)
			norms.push_back((sn[k] / s).normalized())
			cols.push_back(Color.WHITE)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var leaf := StandardMaterial3D.new()
	leaf.vertex_color_use_as_albedo = true
	leaf.roughness = 0.95
	leaf.albedo_color = Color.WHITE
	leaf.backlight_enabled = true
	leaf.backlight = Color(0.25, 0.3, 0.12)
	mesh.surface_set_material(1, leaf)
	return mesh


var _dummy_mat: StandardMaterial3D


func _dummy() -> StandardMaterial3D:
	if _dummy_mat == null:
		_dummy_mat = StandardMaterial3D.new()
	return _dummy_mat


# ---------------------------------------------------------------- 批次

func _batch(kind: String, pos: Vector2, detail := false) -> Batch:
	var cx := floori(pos.x / CHUNK)
	var cz := floori(pos.y / CHUNK)
	var key := "%s|%d|%d|%d" % [kind, cx, cz, int(detail)]
	var b: Batch = _batches.get(key)
	if b == null:
		b = Batch.new()
		b.mesh = _meshes[kind]
		b.mat = _mats.get(kind)
		var chunk_c := Vector2((cx + 0.5) * CHUNK, (cz + 0.5) * CHUNK)
		var d := chunk_c.distance_to(CENTER)
		if detail:
			b.vis_end = 900.0
		elif kind == "gable":
			b.vis_end = 1500.0
		elif kind == "tree":
			b.vis_end = 1300.0
		elif kind == "pole":
			b.vis_end = 700.0
		b.shadows = d < 900.0 and kind != "light"
		_batches[key] = b
	return b


func _flush() -> void:
	for key in _batches:
		var b: Batch = _batches[key]
		if b.count == 0:
			continue
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = true
		mm.mesh = b.mesh
		mm.instance_count = b.count
		mm.buffer = b.data
		var mmi := MultiMeshInstance3D.new()
		mmi.name = key.replace("|", "_")
		mmi.multimesh = mm
		if b.mat:
			mmi.material_override = b.mat
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if b.shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if b.vis_end > 0.0:
			mmi.visibility_range_end = b.vis_end
			mmi.visibility_range_end_margin = 80.0
			mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		if key.begins_with("car|") or key.begins_with("light|") or key.begins_with("train|"):
			mmi.custom_aabb = AABB(Vector3(-5000, -10, -5000), Vector3(10000, 400, 10000))
		mmi.set_meta("collide", false)
		_root.add_child(mmi)
	_batches.clear()


# ---------------------------------------------------------------- 地标

func _landmarks() -> void:
	for lm in LANDMARKS:
		var path: String = lm[0]
		if not ResourceLoader.exists(path):
			continue
		var want: Vector2 = lm[1]
		var i := int(floor((want.x - ORIGIN.x) / PITCH.x))
		var j := int(floor((want.y - ORIGIN.y) / PITCH.y))
		var blk := Rect2(line_x(i) + half_x(i), line_z(j) + half_z(j), 0.0, 0.0)
		blk.end = Vector2(line_x(i + 1) - half_x(i + 1), line_z(j + 1) - half_z(j + 1))
		reserved.append(blk.grow(-1.0))
		var c := blk.get_center()
		var inst := (load(path) as PackedScene).instantiate() as Node3D
		inst.position = Vector3(c.x, 0.0, c.y)
		inst.rotation.y = float(lm[2])
		_root.add_child(inst)
		apply_mats(inst)
		var top: float = lm[3]
		_light(Vector3(c.x, top + 1.0, c.y), Color(1.0, 0.12, 0.06, 9.0), 1.6, 1, rng.randf())
		# 塔身中段的航空障碍灯
		var h := top * 0.5
		while h > 60.0:
			_light(Vector3(c.x, h, c.y), Color(1.0, 0.12, 0.06, 4.0), 1.0, 1, rng.randf())
			h -= 90.0
		stats["buildings"] += 1


## 按材质名把 glb 里的占位材质换成 Mats 里的程序化材质（和校园里的 Blender 模型一样）
static func apply_mats(n: Node) -> void:
	var mi := n as MeshInstance3D
	if mi and mi.mesh:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for k in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(k)
			if m and Mats.has(m.resource_name):
				mi.set_surface_override_material(k, Mats.m(m.resource_name))
	for c in n.get_children():
		apply_mats(c)


# ---------------------------------------------------------------- 地面

func _ground() -> void:
	var e := 9000.0
	var h := HOLE
	var kit := MeshKit.new()
	var m: Material = _mats["ground"]
	var rects := [
		Rect2(-e, -e, 2.0 * e, h.position.y + e),
		Rect2(-e, h.end.y, 2.0 * e, e - h.end.y),
		Rect2(-e, h.position.y, h.position.x + e, h.size.y),
		Rect2(h.end.x, h.position.y, e - h.end.x, h.size.y),
	]
	for r in rects:
		kit.face(m, PackedVector3Array([
			Vector3(r.position.x, 0, r.position.y), Vector3(r.end.x, 0, r.position.y),
			Vector3(r.end.x, 0, r.end.y), Vector3(r.position.x, 0, r.end.y),
		]), Vector3.UP)
	var mi := kit.build("CityGround")
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.set_meta("collide", false)
	mi.extra_cull_margin = 10.0
	_root.add_child(mi)


# ---------------------------------------------------------------- 街区

func _blocks() -> void:
	var i0 := int(floor((CENTER.x - RADIUS - ORIGIN.x) / PITCH.x)) - 1
	var i1 := int(ceil((CENTER.x + RADIUS - ORIGIN.x) / PITCH.x)) + 1
	var j0 := int(floor((CENTER.y - RADIUS - ORIGIN.y) / PITCH.y)) - 1
	var j1 := int(ceil((CENTER.y + RADIUS - ORIGIN.y) / PITCH.y)) + 1
	for i in range(i0, i1):
		for j in range(j0, j1):
			var x0 := line_x(i) + half_x(i)
			var x1 := line_x(i + 1) - half_x(i + 1)
			var z0 := line_z(j) + half_z(j)
			var z1 := line_z(j + 1) - half_z(j + 1)
			var r := Rect2(x0, z0, x1 - x0, z1 - z0)
			var c := r.get_center()
			if HOLE.has_point(c):
				continue
			var d := c.distance_to(CENTER)
			if d > RADIUS:
				continue
			if _is_reserved(r):
				continue
			var edges := [art_z(j), art_x(i + 1), art_z(j + 1), art_x(i)]
			_block(i, j, r, d, edges)


func _is_reserved(r: Rect2) -> bool:
	for q in reserved:
		if q.intersects(r):
			return true
	return false


func _block(i: int, j: int, r: Rect2, d: float, edges: Array) -> void:
	var c := r.get_center()
	var hub := hub_factor(c)
	if hash12(float(i) + 17.0, float(j) + 17.0) < 0.07 and hub < 0.4:
		_park(r, d)
		return
	if hub > 0.3:
		_cbd_block(r, hub, edges)
	elif d < DETAIL_RADIUS:
		_near_block(r, edges, d)
	elif d < 1900.0:
		_mid_block(r, edges, hub, d)
	else:
		_far_block(r, hub)


## 把一个矩形随机切成小地块
func _split(r: Rect2, max_size: float, min_size: float) -> Array[Rect2]:
	var out: Array[Rect2] = []
	var stack: Array[Rect2] = [r]
	while not stack.is_empty():
		var q: Rect2 = stack.pop_back()
		var long_x := q.size.x >= q.size.y
		var L := q.size.x if long_x else q.size.y
		if L <= max_size * rng.randf_range(0.8, 1.25) or L < min_size * 2.0:
			out.append(q)
			continue
		var t := rng.randf_range(0.36, 0.64)
		if long_x:
			stack.append(Rect2(q.position, Vector2(q.size.x * t, q.size.y)))
			stack.append(Rect2(q.position + Vector2(q.size.x * t, 0), Vector2(q.size.x * (1.0 - t), q.size.y)))
		else:
			stack.append(Rect2(q.position, Vector2(q.size.x, q.size.y * t)))
			stack.append(Rect2(q.position + Vector2(0, q.size.y * t), Vector2(q.size.x, q.size.y * (1.0 - t))))
	return out


## 地块正面朝向最近的那条街：0 南(+Z) 1 东(+X) 2 北(-Z) 3 西(-X)；返回 [朝向, 到街的距离, 那条街是不是干道]
func _facing(lot: Rect2, blk: Rect2, edges: Array) -> Array:
	var c := lot.get_center()
	# edges 顺序：北边(z0) 东边(x1) 南边(z1) 西边(x0)
	var dn := c.y - blk.position.y
	var de := blk.end.x - c.x
	var ds := blk.end.y - c.y
	var dw := c.x - blk.position.x
	var best := [0, ds, edges[2]]
	if dn < best[1]:
		best = [2, dn, edges[0]]
	if de < best[1]:
		best = [1, de, edges[1]]
	if dw < best[1]:
		best = [3, dw, edges[3]]
	return best


## 占地是不是压到了铁路走廊
func _blocked(fp: Rect2) -> bool:
	for c in CORRIDORS:
		if (c as Rect2).intersects(fp):
			return true
	return false


func _shrink(r: Rect2, m: float) -> Rect2:
	return Rect2(r.position + Vector2(m, m), r.size - Vector2(m, m) * 2.0)


func _pick(arr: Array) -> Color:
	return Color(arr[rng.randi() % arr.size()])


# ---------------------------------------------------------------- 各类街区

## 近处：独栋住宅为主，夹着小公寓，临干道是商住楼
func _near_block(blk: Rect2, edges: Array, d: float) -> void:
	# 偶尔先切出一块给大一点的公寓楼
	var lots: Array[Rect2] = []
	if rng.randf() < 0.35:
		var w := minf(rng.randf_range(24.0, 36.0), blk.size.x - 4.0)
		var dd := minf(rng.randf_range(13.0, 17.0), blk.size.y * 0.5)
		var at_north := rng.randf() < 0.5
		var big := Rect2(blk.position.x + rng.randf_range(0.0, blk.size.x - w), blk.position.y if at_north else blk.end.y - dd, w, dd)
		var f := _facing(big, blk, edges)
		_apartment(_shrink(big, 1.2), f[0], rng.randi_range(5, 11) if f[2] else rng.randi_range(4, 8), f[2])
		# 剩下的部分
		var rest := Rect2(blk.position.x, blk.position.y + dd if at_north else blk.position.y, blk.size.x, blk.size.y - dd)
		lots.append_array(_split(rest, 13.5, 6.5))
		var side_l := Rect2(blk.position.x, big.position.y, big.position.x - blk.position.x, dd)
		var side_r := Rect2(big.end.x, big.position.y, blk.end.x - big.end.x, dd)
		for s in [side_l, side_r]:
			if s.size.x > 7.0:
				lots.append_array(_split(s, 13.5, 6.5))
	else:
		lots = _split(blk, 13.5, 6.5)
	for lot in lots:
		if lot.size.x < 5.5 or lot.size.y < 5.5:
			continue
		var f := _facing(lot, blk, edges)
		var on_art: bool = f[2] and float(f[1]) < 16.0
		var roll := rng.randf()
		if on_art and roll < 0.75:
			_shop_building(_shrink(lot, 0.6), f[0], rng.randi_range(3, 8))
		elif roll < 0.68:
			_house(lot, f[0])
		elif roll < 0.9:
			_apartment(_shrink(lot, rng.randf_range(0.8, 1.4)), f[0], rng.randi_range(2, 5), false)
		else:
			_shop_building(_shrink(lot, 0.8), f[0], rng.randi_range(2, 5))


## 中间一圈：中高层为主，空出来的地方由地面着色器画民居屋顶
func _mid_block(blk: Rect2, edges: Array, hub: float, d: float) -> void:
	var lots := _split(blk, rng.randf_range(24.0, 34.0), 12.0)
	var p_build := clampf(0.42 + hub * 1.2 - (d - DETAIL_RADIUS) / 4000.0, 0.25, 0.9)
	for lot in lots:
		var f := _facing(lot, blk, edges)
		var on_art: bool = f[2] and float(f[1]) < 22.0
		if rng.randf() > (p_build + (0.25 if on_art else 0.0)):
			continue
		var floors := int(rng.randf_range(4.0, 12.0) * (1.0 + hub * 2.0) + (3.0 if on_art else 0.0))
		var fp := _shrink(lot, rng.randf_range(1.0, 2.5))
		var roll := rng.randf()
		if roll < 0.45:
			_apartment(fp, f[0], floors, on_art)
		elif roll < 0.8:
			_office(fp, f[0], floors, 0 if rng.randf() < 0.5 else 2, on_art)
		else:
			_shop_building(fp, f[0], mini(floors, 9))


## 远处：只放零星的中高层
func _far_block(blk: Rect2, hub: float) -> void:
	var n := rng.randi_range(0, 2) + int(hub * 6.0)
	for k in n:
		var w := rng.randf_range(16.0, 32.0)
		var dd := rng.randf_range(14.0, 26.0)
		if w > blk.size.x - 4.0 or dd > blk.size.y - 4.0:
			continue
		var fp := Rect2(blk.position.x + rng.randf_range(2.0, blk.size.x - w - 2.0), blk.position.y + rng.randf_range(2.0, blk.size.y - dd - 2.0), w, dd)
		var floors := int(rng.randf_range(6.0, 18.0) * (1.0 + hub * 2.5))
		if rng.randf() < 0.5:
			_apartment(fp, rng.randi() % 4, floors, false)
		else:
			_office(fp, rng.randi() % 4, floors, [0, 2, 3][rng.randi() % 3], false)


## 市中心：整块裙楼 + 一两栋塔楼
func _cbd_block(blk: Rect2, hub: float, edges: Array) -> void:
	var inset := rng.randf_range(2.0, 4.0)
	var pod := _shrink(blk, inset)
	var pod_floors := rng.randi_range(2, 5)
	var pod_h := pod_floors * 4.2
	var pf := rng.randi() % 4
	_add_box("box", pod, 0.0, pod_h, pf, _pick(OFFICE_WALLS), 2 if rng.randf() < 0.6 else 0, 4.2, rng.randf(), true, 0.2)
	var towers := 1 if blk.size.x < 70.0 or rng.randf() < 0.45 else 2
	for k in towers:
		var tw := rng.randf_range(26.0, 42.0)
		var td := rng.randf_range(24.0, minf(40.0, pod.size.y - 6.0))
		var cx := pod.position.x + (pod.size.x * (0.27 if k == 0 else 0.73) if towers == 2 else pod.size.x * 0.5)
		cx += rng.randf_range(-4.0, 4.0)
		var cz := pod.get_center().y + rng.randf_range(-3.0, 3.0)
		tw = minf(tw, (pod.size.x / towers) - 6.0)
		var fp := Rect2(cx - tw * 0.5, cz - td * 0.5, tw, td)
		var H := 60.0 + hub * rng.randf_range(70.0, 230.0)
		_tower(fp, pod_h, H, hub)


func _park(blk: Rect2, d: float) -> void:
	if d > DETAIL_RADIUS * 1.8:
		return
	var inner := _shrink(blk, 3.0)
	var nx := int(inner.size.x / 9.0)
	var nz := int(inner.size.y / 9.0)
	for a in nx:
		for b in nz:
			if rng.randf() < 0.3:
				continue
			var p := inner.position + Vector2((a + 0.5) * inner.size.x / nx, (b + 0.5) * inner.size.y / nz)
			p += Vector2(rng.randf_range(-3.0, 3.0), rng.randf_range(-3.0, 3.0))
			_tree(p, rng.randf_range(0.9, 1.5))


# ---------------------------------------------------------------- 各类建筑

## 加一个立方体实例。fp 为占地（世界坐标 x/z），face 为正面朝向（0 南 1 东 2 北 3 西）
func _add_box(kind: String, fp: Rect2, y0: float, h: float, face: int, wall: Color, style: int, fh: float, tint := 0.3, shop := false, bay := 0.4, detail := false) -> void:
	var c := fp.get_center()
	var w := fp.size.x
	var dd := fp.size.y
	if face % 2 == 1:
		w = fp.size.y
		dd = fp.size.x
	var basis := Basis(Vector3.UP, face * PI * 0.5) * Basis.from_scale(Vector3(w, h, dd))
	var xf := Transform3D(basis, Vector3(c.x, y0, c.y))
	wall.a = bay
	var cus := Color(float(style), fh, rng.randf() * 997.0, tint + (1.0 if shop else 0.0))
	_batch(kind, c, detail).add(xf, wall, cus)
	if y0 < 0.5 and not detail:
		_add_box_collider(Vector3(c.x, y0, c.y), face * PI * 0.5, Vector3(w, h, dd))


func _house(lot: Rect2, face: int) -> void:
	if _blocked(lot):
		return
	var m := rng.randf_range(0.9, 1.8)
	var fp := _shrink(lot, m)
	fp.size.x = minf(fp.size.x, 11.0)
	fp.size.y = minf(fp.size.y, 11.0)
	if fp.size.x < 5.0 or fp.size.y < 5.0:
		return
	# 往街那边靠
	var lc := lot.get_center()
	var off := Vector2.ZERO
	match face:
		0: off = Vector2(0, (lot.size.y - fp.size.y) * 0.5 - m)
		2: off = Vector2(0, -(lot.size.y - fp.size.y) * 0.5 + m)
		1: off = Vector2((lot.size.x - fp.size.x) * 0.5 - m, 0)
		3: off = Vector2(-(lot.size.x - fp.size.x) * 0.5 + m, 0)
	fp.position = lc + off - fp.size * 0.5
	var floors := 2 if rng.randf() < 0.85 else 3
	var wall_h := floors * 2.9 + 0.3
	_add_box("box", fp, 0.0, wall_h, face, _pick(HOUSE_WALLS), 4, 2.9, 0.3, false, 0.38)
	# 坡屋顶：屋脊沿长边
	var ridge_along_x := fp.size.x >= fp.size.y
	var span := fp.size.y if ridge_along_x else fp.size.x
	var length := fp.size.x if ridge_along_x else fp.size.y
	var roof_h := span * rng.randf_range(0.22, 0.34)
	var c := fp.get_center()
	var basis := Basis(Vector3.UP, 0.0 if ridge_along_x else PI * 0.5) * Basis.from_scale(Vector3(length + 0.7, roof_h, span + 0.8))
	var roof_col := _pick(ROOF_COLORS)
	_batch("gable", c).add(Transform3D(basis, Vector3(c.x, wall_h, c.y)), roof_col, Color(7.0, 3.0, rng.randf() * 997.0, 0.0))
	stats["buildings"] += 1


func _apartment(fp: Rect2, face: int, floors: int, shop: bool) -> void:
	if _blocked(fp):
		return
	if fp.size.x < 6.0 or fp.size.y < 6.0:
		return
	floors = maxi(floors, 2)
	var fh := 3.0
	var h := floors * fh + 1.0
	_add_box("box", fp, 0.0, h, face, _pick(APT_WALLS), 1, fh, 0.3, shop, rng.randf_range(0.55, 0.72))
	_roof_stuff(fp, h, face)
	stats["buildings"] += 1


func _office(fp: Rect2, face: int, floors: int, style: int, shop: bool) -> void:
	if _blocked(fp):
		return
	if fp.size.x < 6.0 or fp.size.y < 6.0:
		return
	floors = maxi(floors, 3)
	var fh := 3.7
	var h := floors * fh + 1.0
	var bay := 0.1 if style == 2 else (0.04 if style == 3 else rng.randf_range(0.15, 0.35))
	_add_box("box", fp, 0.0, h, face, _pick(OFFICE_WALLS if style != 3 else TOWER_WALLS), style, fh, rng.randf(), shop, bay)
	_roof_stuff(fp, h, face)
	stats["buildings"] += 1


## 临街商住楼：首层商铺，侧面挂竖招牌
func _shop_building(fp: Rect2, face: int, floors: int) -> void:
	if _blocked(fp):
		return
	if fp.size.x < 5.0 or fp.size.y < 5.0:
		return
	var fh := 3.2
	var h := floors * fh + 0.8
	var style := 0 if rng.randf() < 0.6 else 1
	_add_box("box", fp, 0.0, h, face, _pick(APT_WALLS if style == 1 else OFFICE_WALLS), style, fh, 0.3, true, rng.randf_range(0.2, 0.5))
	if floors >= 3 and rng.randf() < 0.75:
		_sign(fp, face, h)
	_roof_stuff(fp, h, face)
	stats["buildings"] += 1


## 竖招牌：贴在正面一角，往外挑出来
func _sign(fp: Rect2, face: int, h: float) -> void:
	var dirs := [Vector2(0, 1), Vector2(1, 0), Vector2(0, -1), Vector2(-1, 0)]
	var out: Vector2 = dirs[face]
	var side := Vector2(out.y, -out.x)
	var c := fp.get_center()
	var half_w := (fp.size.x if face % 2 == 0 else fp.size.y) * 0.5
	var half_d := (fp.size.y if face % 2 == 0 else fp.size.x) * 0.5
	var s := 1.0 if rng.randf() < 0.5 else -1.0
	var p := c + out * (half_d + 0.6) + side * s * (half_w - 0.8)
	var sh := minf(rng.randf_range(4.0, 9.0), h - 4.5)
	if sh < 2.5:
		return
	var y0 := rng.randf_range(3.5, maxf(3.6, h - sh - 0.5))
	# 招牌薄的那面朝侧面，宽面朝街道两头（行人看得到）
	var fp_sign := Rect2(p - Vector2(0.45, 0.45), Vector2(0.9, 0.9))
	var sface := (face + 1) % 4
	var basis := Basis(Vector3.UP, sface * PI * 0.5) * Basis.from_scale(Vector3(1.0, sh, 0.35))
	_batch("box", p).add(Transform3D(basis, Vector3(p.x, y0, p.y)), Color(1, 1, 1, 0.5), Color(6.0, 3.0, rng.randf() * 997.0, 0.0))


func _tower(fp: Rect2, y0: float, H: float, hub: float) -> void:
	var round := rng.randf() < 0.16
	var style := 3 if rng.randf() < 0.65 else 2
	var wall := _pick(TOWER_WALLS)
	var tint := rng.randf()
	var fh := 4.0
	var face := rng.randi() % 4
	var bay := 0.04 if style == 3 else 0.1
	var c := fp.get_center()
	if round:
		var dia := minf(fp.size.x, fp.size.y)
		var basis := Basis.from_scale(Vector3(dia, H - y0, dia))
		var cus := Color(float(style), fh, rng.randf() * 997.0, tint)
		var col := wall
		col.a = bay
		_batch("cyl", c).add(Transform3D(basis, Vector3(c.x, y0, c.y)), col, cus)
		# 顶部收一圈
		var basis2 := Basis.from_scale(Vector3(dia * 0.78, 9.0, dia * 0.78))
		_batch("cyl", c).add(Transform3D(basis2, Vector3(c.x, H, c.y)), col, Color(5.0, fh, rng.randf() * 997.0, tint))
		_lights_on_roof(Rect2(c - Vector2(dia, dia) * 0.39, Vector2(dia, dia) * 0.78), H + 9.0)
		_mast(c, H + 9.0, rng.randf_range(8.0, 25.0))
		stats["buildings"] += 1
		return
	# 方塔：下段、上段收进，顶上一个设备层
	var split := rng.randf_range(0.5, 0.72)
	var h1 := (H - y0) * split
	_add_box("box", fp, y0, h1, face, wall, style, fh, tint, false, bay)
	var fp2 := _shrink(fp, rng.randf_range(2.0, 4.5))
	if rng.randf() < 0.3:
		fp2 = Rect2(fp.position + Vector2(rng.randf_range(0.0, 4.0), rng.randf_range(0.0, 4.0)), fp.size * rng.randf_range(0.72, 0.86))
	_add_box("box", fp2, y0 + h1, H - y0 - h1, face, wall, style, fh, tint, false, bay)
	var crown := _shrink(fp2, rng.randf_range(2.0, 5.0))
	var crown_h := rng.randf_range(5.0, 12.0)
	_add_box("box", crown, H, crown_h, face, wall.darkened(0.1), 5, fh, tint, false, 0.5)
	_lights_on_roof(fp2, H)
	_lights_on_roof(crown, H + crown_h)
	if rng.randf() < 0.55:
		_mast(crown.get_center(), H + crown_h, rng.randf_range(6.0, 30.0))
	stats["buildings"] += 1


## 立在地上的楼：在可步行范围里就加一个盒子碰撞体（base 为底面中心）
func _add_box_collider(base: Vector3, yaw: float, size: Vector3) -> void:
	if not make_collision or not _walk_zone.has_point(Vector2(base.x, base.z)):
		return
	var shape := BoxShape3D.new()
	shape.size = size
	_colliders.append([Transform3D(Basis(Vector3.UP, yaw), base + Vector3(0, size.y * 0.5, 0)), shape])


## 所有碰撞体放进一个静态刚体（不建几万个节点），再铺一块无限大的地面
func _collision() -> void:
	if not make_collision:
		return
	var body := StaticBody3D.new()
	body.name = "CityCollision"
	var ground := WorldBoundaryShape3D.new()
	ground.plane = Plane(Vector3.UP, 0.0)
	_colliders.append([Transform3D.IDENTITY, ground])
	for c in _colliders:
		var id := body.create_shape_owner(body)
		body.shape_owner_add_shape(id, c[1])
		body.shape_owner_set_transform(id, c[0])
	stats["colliders"] = _colliders.size()
	_colliders.clear()
	_root.add_child(body)


## 楼顶杂物：电梯机房、水箱、空调外机、天线、航空障碍灯
func _roof_stuff(fp: Rect2, top: float, face: int) -> void:
	var w := fp.size.x
	var dd := fp.size.y
	if w < 7.0 or dd < 7.0:
		return
	if rng.randf() < 0.6:
		var pw := minf(rng.randf_range(3.0, 6.0), w * 0.4)
		var pd := minf(rng.randf_range(3.0, 5.0), dd * 0.4)
		var px := fp.position.x + rng.randf_range(1.0, w - pw - 1.0)
		var pz := fp.position.y + rng.randf_range(1.0, dd - pd - 1.0)
		_add_box("box", Rect2(px, pz, pw, pd), top, rng.randf_range(2.6, 3.4), face, _pick(APT_WALLS).darkened(0.08), 5, 3.0, 0.3, false, 0.5)
	if top < 45.0 and rng.randf() < 0.35:
		var r := rng.randf_range(1.0, 1.6)
		var tx := fp.position.x + rng.randf_range(r + 0.8, w - r - 0.8)
		var tz := fp.position.y + rng.randf_range(r + 0.8, dd - r - 0.8)
		_add_box("box", Rect2(tx - r, tz - r, r * 2.0, r * 2.0), top, 0.7, 0, Color("6d7176"), 5, 3.0, 0.3, false, 0.5, true)
		var col := Color("d9dcda")
		col.a = 0.5
		_batch("cyl", Vector2(tx, tz), true).add(Transform3D(Basis.from_scale(Vector3(r * 2.0, 2.1, r * 2.0)), Vector3(tx, top + 0.7, tz)), col, Color(5.0, 3.0, rng.randf() * 997.0, 0.0))
	if rng.randf() < 0.6:
		for k in rng.randi_range(2, 6):
			var ux := fp.position.x + rng.randf_range(1.0, w - 2.0)
			var uz := fp.position.y + rng.randf_range(1.0, dd - 2.0)
			_add_box("box", Rect2(ux, uz, 1.0, 0.75), top, 0.85, rng.randi() % 4, Color("c9ccc9"), 5, 3.0, 0.3, false, 0.5, true)
	if top > 45.0:
		_lights_on_roof(fp, top)
		if rng.randf() < 0.4:
			_mast(fp.get_center() + Vector2(rng.randf_range(-2, 2), rng.randf_range(-2, 2)), top, rng.randf_range(4.0, 12.0))


func _mast(p: Vector2, y0: float, h: float) -> void:
	var col := Color("8b9096")
	col.a = 0.5
	_batch("cyl", p).add(Transform3D(Basis.from_scale(Vector3(0.5, h, 0.5)), Vector3(p.x, y0, p.y)), col, Color(5.0, 3.0, 0.0, 0.0))
	_light(Vector3(p.x, y0 + h + 0.4, p.y), Color(1.0, 0.12, 0.06, 7.0), 1.1, 1, rng.randf())


## 楼顶四角的红色航空障碍灯（闪烁）
func _lights_on_roof(fp: Rect2, y: float) -> void:
	var ph := rng.randf()
	for corner in [fp.position, Vector2(fp.end.x, fp.position.y), fp.end, Vector2(fp.position.x, fp.end.y)]:
		var q: Vector2 = corner + (fp.get_center() - corner).normalized() * 0.6
		_light(Vector3(q.x, y + 0.5, q.y), Color(1.0, 0.1, 0.05, 6.0), 0.9, 1, ph)


func _light(p: Vector3, col: Color, size: float, kind: int, phase: float) -> void:
	_batch("light", Vector2(p.x, p.z)).add(Transform3D(Basis.IDENTITY, p), col, Color(size, float(kind), phase, 0.0))
	stats["lamps"] += 1


func _tree(p: Vector2, s: float) -> void:
	if _blocked(Rect2(p - Vector2(2, 2), Vector2(4, 4))):
		return
	if make_collision and _walk_zone.has_point(p):
		var trunk := CylinderShape3D.new()
		trunk.radius = 0.2 * s
		trunk.height = 3.0
		_colliders.append([Transform3D(Basis.IDENTITY, Vector3(p.x, 1.5, p.y)), trunk])
	var basis := Basis(Vector3.UP, rng.randf() * TAU) * Basis.from_scale(Vector3(s, s * rng.randf_range(0.9, 1.15), s))
	var g := Color(rng.randf_range(0.2, 0.32), rng.randf_range(0.36, 0.5), rng.randf_range(0.12, 0.2))
	_batch("tree", p).add(Transform3D(basis, Vector3(p.x, 0.0, p.y)), g, Color(0, 0, 0, 0))
	stats["trees"] += 1


# ---------------------------------------------------------------- 路上：车、路灯、行道树

## 一条路被校园挡住时要拆成两段：返回 [起点, 终点] 列表（沿路方向的坐标）
func _segments(fixed: float, along_x: bool, half_len: float, c_along: float) -> Array:
	var a := c_along - half_len
	var b := c_along + half_len
	var lo: float
	var hi: float
	var crosses: bool
	if along_x:
		crosses = fixed > HOLE.position.y and fixed < HOLE.end.y
		lo = HOLE.position.x
		hi = HOLE.end.x
	else:
		crosses = fixed > HOLE.position.x and fixed < HOLE.end.x
		lo = HOLE.position.y
		hi = HOLE.end.y
	if not crosses or b < lo or a > hi:
		return [[a, b]]
	var out := []
	if lo - a > 20.0:
		out.append([a, lo])
	if b - hi > 20.0:
		out.append([hi, b])
	return out


func _traffic() -> void:
	var R := TRAFFIC_RADIUS
	var i0 := int(floor((CENTER.x - R - ORIGIN.x) / PITCH.x))
	var i1 := int(ceil((CENTER.x + R - ORIGIN.x) / PITCH.x))
	for i in range(i0, i1 + 1):
		var x := line_x(i)
		var dx := x - CENTER.x
		if absf(dx) >= R:
			continue
		var hl := sqrt(R * R - dx * dx)
		for seg in _segments(x, false, hl, CENTER.y):
			_lanes(Vector2(x, seg[0]), Vector2(x, seg[1]), art_x(i))
	var j0 := int(floor((CENTER.y - R - ORIGIN.y) / PITCH.y))
	var j1 := int(ceil((CENTER.y + R - ORIGIN.y) / PITCH.y))
	for j in range(j0, j1 + 1):
		var z := line_z(j)
		var dz := z - CENTER.y
		if absf(dz) >= R:
			continue
		var hl := sqrt(R * R - dz * dz)
		for seg in _segments(z, true, hl, CENTER.x):
			_lanes(Vector2(seg[0], z), Vector2(seg[1], z), art_z(j))


## 一段路上的所有车道（靠左行驶）：a → b 为路的一段
func _lanes(a: Vector2, b: Vector2, arterial: bool) -> void:
	var offsets := [2.25, 6.75] if arterial else [1.75]
	var spacing := 30.0 if arterial else 58.0
	for off in offsets:
		for sgn in [1.0, -1.0]:
			# sgn = 1：a→b 方向，靠左；sgn = -1：b→a 方向
			var start := a if sgn > 0.0 else b
			var end := b if sgn > 0.0 else a
			var lane_dir := (end - start).normalized()
			var lane_left := Vector2(lane_dir.y, -lane_dir.x)
			var p0: Vector2 = start + lane_left * float(off)
			var L := start.distance_to(end)
			var n := int(L / spacing)
			var spd := rng.randf_range(9.0, 13.0) if not arterial else rng.randf_range(11.0, 16.0)
			if off > 5.0:
				spd += 2.5
			var yaw := atan2(-lane_dir.y, lane_dir.x)
			var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(p0.x, 0.0, p0.y))
			for k in n:
				var phase := (k + rng.randf_range(0.0, 0.7)) / float(n)
				var col := _pick(CAR_COLORS)
				_batch("car", (a + b) * 0.5).add(xf, col, Color(L, spd, phase, 0.0))
				stats["cars"] += 1


## 高架桥 + 双线轨道 + 接触网立柱，再放几列来回跑的电车
func _railway() -> void:
	var kit := MeshKit.new()
	var conc := Mats.m("concrete")
	var iron := Mats.m("iron")
	var steel := Mats.m("post_gray")
	var L := RAIL_HALF_LEN
	var y := RAIL_Y
	var z := RAIL_Z
	kit.box(conc, Vector3(0, y - 0.75, z), Vector3(2.0 * L, 1.5, 9.6))
	kit.box(Mats.m("band"), Vector3(0, y - 1.62, z), Vector3(2.0 * L, 0.25, 8.4))
	for sz in [-1.0, 1.0]:
		kit.box(conc, Vector3(0, y + 0.55, z + sz * 4.62), Vector3(2.0 * L, 1.1, 0.36))
		kit.box(Mats.m("band"), Vector3(0, y + 1.13, z + sz * 4.62), Vector3(2.0 * L, 0.06, 0.42))
	kit.box(Mats.m("asphalt"), Vector3(0, y + 0.06, z), Vector3(2.0 * L, 0.12, 8.6), Color(0.85, 0.82, 0.78))
	for tz in [-2.0, 2.0]:
		for rz in [-0.72, 0.72]:
			kit.box(iron, Vector3(0, y + 0.26, z + tz + rz), Vector3(2.0 * L, 0.16, 0.08))
	# 桥墩：跨过马路的地方不立
	var x := -L + 12.0
	while x < L:
		if not _over_road_x(x, 2.5):
			kit.box(conc, Vector3(x, (y - 1.75) * 0.5, z), Vector3(1.7, y - 1.75, 2.4))
			kit.box(conc, Vector3(x, y - 2.05, z), Vector3(2.2, 0.6, 8.8))
			_add_box_collider(Vector3(x, 0.0, z), 0.0, Vector3(1.7, y - 1.75, 2.4))
		x += 26.0
	# 接触网立柱和横梁
	x = -L + 20.0
	while x < L:
		if absf(x - CENTER.x) < 1600.0:
			for sz in [-1.0, 1.0]:
				kit.cyl(steel, Vector3(x, y + 1.1, z + sz * 4.3), Vector3(x, y + 6.6, z + sz * 4.3), 0.13, 0.11, 6, true)
			kit.box(steel, Vector3(x, y + 6.3, z), Vector3(0.16, 0.22, 8.9))
		x += 50.0
	for tz in [-2.0, 2.0]:
		kit.box(Mats.m("wire"), Vector3(0, y + 5.55, z + tz), Vector3(2.0 * L, 0.03, 0.03))
	# 桥面（只在能走到的范围里）：双击降落到高架上也能站住
	if make_collision:
		var x0 := WALK_RECT.position.x - 40.0
		var x1 := WALK_RECT.end.x + 40.0
		var deck := BoxShape3D.new()
		deck.size = Vector3(x1 - x0, 1.6, 9.6)
		_colliders.append([Transform3D(Basis.IDENTITY, Vector3((x0 + x1) * 0.5, y - 0.75, z)), deck])
		for sz in [-1.0, 1.0]:
			var wall := BoxShape3D.new()
			wall.size = Vector3(x1 - x0, 1.2, 0.36)
			_colliders.append([Transform3D(Basis.IDENTITY, Vector3((x0 + x1) * 0.5, y + 0.6, z + sz * 4.62)), wall])
	var mi := kit.build("Railway")
	mi.set_meta("collide", false)
	_root.add_child(mi)
	# 电车：每个方向 3 列，每列 8 节；靠左行驶
	var length := 2.0 * L
	for dir in [1.0, -1.0]:
		var tz: float = z - 2.0 * dir
		var x0: float = -L if dir > 0.0 else L
		var yaw := 0.0 if dir > 0.0 else PI
		var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(x0, y + 0.2, tz))
		var spd := rng.randf_range(19.0, 23.0)
		for t in 3:
			var stripe := rng.randf()
			var start := t / 3.0 + rng.randf_range(0.0, 0.08)
			for k in 8:
				var phase := start - k * 20.2 / length
				_batch("train", Vector2(0, z)).add(xf, Color("c9ced3"), Color(length, spd, fposmod(phase, 1.0), stripe))


## 某个 x 处是不是正好在一条南北向马路上（margin 为额外留的余量）
func _over_road_x(x: float, margin: float) -> bool:
	var i := int(round((x - ORIGIN.x) / PITCH.x))
	return absf(x - line_x(i)) < half_x(i) - (ART_WALK if art_x(i) else LOCAL_WALK) + margin


func _street_lamps() -> void:
	var R := LAMP_RADIUS
	var spacing := 32.0
	var i0 := int(floor((CENTER.x - R - ORIGIN.x) / PITCH.x))
	var i1 := int(ceil((CENTER.x + R - ORIGIN.x) / PITCH.x))
	for i in range(i0, i1 + 1):
		var x := line_x(i)
		var dx := x - CENTER.x
		if absf(dx) >= R:
			continue
		var hl := sqrt(R * R - dx * dx)
		var col := _lamp_color(i * 31)
		var off := half_x(i) - (ART_WALK if art_x(i) else LOCAL_WALK) + 0.45
		var z := floorf((CENTER.y - hl) / spacing) * spacing + spacing * 0.5
		while z < CENTER.y + hl:
			for s in [-1.0, 1.0]:
				var p := Vector2(x + s * off, z)
				if not HOLE.grow(2.0).has_point(p) and not _in_crossing(p):
					_lamp(p, Vector2(-s, 0.0), col)
			z += spacing
	var j0 := int(floor((CENTER.y - R - ORIGIN.y) / PITCH.y))
	var j1 := int(ceil((CENTER.y + R - ORIGIN.y) / PITCH.y))
	for j in range(j0, j1 + 1):
		var z := line_z(j)
		var dz := z - CENTER.y
		if absf(dz) >= R:
			continue
		var hl := sqrt(R * R - dz * dz)
		var col := _lamp_color(j * 17 + 5)
		var off := half_z(j) - (ART_WALK if art_z(j) else LOCAL_WALK) + 0.45
		var x := floorf((CENTER.x - hl) / spacing) * spacing + spacing * 0.5
		while x < CENTER.x + hl:
			for s in [-1.0, 1.0]:
				var p := Vector2(x, z + s * off)
				if not HOLE.grow(2.0).has_point(p) and not _in_crossing(p):
					_lamp(p, Vector2(0.0, -s), col)
			x += spacing


## 一盏路灯：p 灯杆位置，arm 灯臂伸出的方向（朝马路中间）
func _lamp(p: Vector2, arm: Vector2, col: Color) -> void:
	var head := p + arm * 1.3
	_light(Vector3(head.x, 6.88, head.y), col, 0.55, 0, 0.0)
	if p.distance_to(CENTER) < 720.0:
		# 局部 -X 轴转到 arm 方向
		var yaw := atan2(arm.y, -arm.x)
		_batch("pole", p).add(Transform3D(Basis(Vector3.UP, yaw), Vector3(p.x, 0.06, p.y)), Color.WHITE, Color(0, 0, 0, 0))


## 是不是落在路口里（路灯不要立在马路中间）
func _in_crossing(p: Vector2) -> bool:
	var i := int(round((p.x - ORIGIN.x) / PITCH.x))
	var j := int(round((p.y - ORIGIN.y) / PITCH.y))
	return absf(p.x - line_x(i)) < half_x(i) + 0.5 and absf(p.y - line_z(j)) < half_z(j) + 0.5


func _lamp_color(k: int) -> Color:
	if hash12(float(k), 3.0) < 0.5:
		return Color(1.0, 0.72, 0.42, 3.2)
	return Color(0.88, 0.93, 1.0, 3.0)


## 干道两边的行道树（近处）
func _street_trees() -> void:
	var R := 1000.0
	var i0 := int(floor((CENTER.x - R - ORIGIN.x) / PITCH.x))
	var i1 := int(ceil((CENTER.x + R - ORIGIN.x) / PITCH.x))
	for i in range(i0, i1 + 1):
		if not art_x(i):
			continue
		var x := line_x(i)
		var hl := sqrt(maxf(R * R - pow(x - CENTER.x, 2.0), 0.0))
		var z := CENTER.y - hl
		while z < CENTER.y + hl:
			for s in [-1.0, 1.0]:
				var p := Vector2(x + s * (ART_HALF - 1.7), z)
				if not HOLE.grow(3.0).has_point(p) and not _near_cross_road(p):
					_tree(p, rng.randf_range(0.75, 1.0))
			z += 11.0
	var j0 := int(floor((CENTER.y - R - ORIGIN.y) / PITCH.y))
	var j1 := int(ceil((CENTER.y + R - ORIGIN.y) / PITCH.y))
	for j in range(j0, j1 + 1):
		if not art_z(j):
			continue
		var z := line_z(j)
		var hl := sqrt(maxf(R * R - pow(z - CENTER.y, 2.0), 0.0))
		var x := CENTER.x - hl
		while x < CENTER.x + hl:
			for s in [-1.0, 1.0]:
				var p := Vector2(x, z + s * (ART_HALF - 1.7))
				if not HOLE.grow(3.0).has_point(p) and not _near_cross_road(p):
					_tree(p, rng.randf_range(0.75, 1.0))
			x += 11.0


## 是不是在路口附近（行道树别种在马路中间）
func _near_cross_road(p: Vector2) -> bool:
	var i := int(round((p.x - ORIGIN.x) / PITCH.x))
	var j := int(round((p.y - ORIGIN.y) / PITCH.y))
	var dx := absf(p.x - line_x(i))
	var dz := absf(p.y - line_z(j))
	return dx < half_x(i) - 2.5 or dz < half_z(j) - 2.5 or (dx < half_x(i) + 2.0 and dz < half_z(j) + 2.0)


# ---------------------------------------------------------------- 远山

## 城市外面一圈连绵的远山（北边和西边高一些）
func _mountains() -> void:
	var noise := FastNoiseLite.new()
	noise.seed = 31
	noise.frequency = 3.2
	noise.fractal_octaves = 4
	var kit := MeshKit.new()
	var mat := Mats.m("hill")
	var seg := 220
	var r0 := 7600.0
	var pts_top: Array[Vector3] = []
	var pts_bot: Array[Vector3] = []
	for k in seg + 1:
		var a := TAU * k / seg
		var dir := Vector2(sin(a), -cos(a))
		var n := noise.get_noise_1d(float(k) / seg) * 0.5 + 0.5
		var north := 0.5 + 0.5 * maxf(0.0, -cos(a - 0.5))
		var h := 180.0 + 900.0 * n * n * north + 140.0 * noise.get_noise_1d(float(k) / seg * 4.0 + 9.0)
		var r := r0 + 900.0 * noise.get_noise_1d(float(k) / seg * 2.0 + 3.0)
		pts_top.append(Vector3(CENTER.x + dir.x * r, h, CENTER.y + dir.y * r))
		pts_bot.append(Vector3(CENTER.x + dir.x * (r - 1400.0), -40.0, CENTER.y + dir.y * (r - 1400.0)))
	for k in seg:
		var a0 := pts_bot[k]
		var a1 := pts_bot[k + 1]
		var b0 := pts_top[k]
		var b1 := pts_top[k + 1]
		var n := (a1 - a0).cross(b0 - a0).normalized()
		if n.dot(Vector3(CENTER.x, 0, CENTER.y) - a0) < 0.0:
			n = -n
		kit.face(mat, PackedVector3Array([a0, a1, b1, b0]), n)
	var mi := kit.build("Mountains")
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.set_meta("collide", false)
	_root.add_child(mi)
