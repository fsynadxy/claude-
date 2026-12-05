@tool
extends RefCounted
## 小物件：路灯、长椅、车棚和自行车、自动贩卖机、电线杆和电线、民居、
## 花坛、绿篱、旗杆、球门、校门、围墙、跑道等

const Mats := preload("res://scripts/mats.gd")
const MeshKit := preload("res://scripts/mesh_kit.gd")
const School := preload("res://scripts/build/school.gd")


## 铸铁路灯，返回灯头中心（kit 根坐标）
static func street_lamp(kit: MeshKit, pos: Vector3) -> Vector3:
	var iron := Mats.m("iron")
	kit.cyl(iron, pos, pos + Vector3(0, 0.55, 0), 0.13, 0.09, 8)
	kit.cyl(iron, pos, pos + Vector3(0, 3.75, 0), 0.055, 0.042, 8)
	var hp := pos + Vector3(0, 4.0, 0)
	kit.box(Mats.m("lamp_glass"), hp, Vector3(0.3, 0.4, 0.3))
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			kit.box(iron, hp + Vector3(sx * 0.16, 0, sz * 0.16), Vector3(0.035, 0.44, 0.035))
	kit.box(iron, hp + Vector3(0, 0.23, 0), Vector3(0.42, 0.05, 0.42))
	kit.push(Transform3D(Basis(Vector3.UP, PI * 0.25), hp + Vector3(0, 0.25, 0)))
	kit.cyl(iron, Vector3.ZERO, Vector3(0, 0.2, 0), 0.3, 0.02, 4)
	kit.pop()
	kit.box(iron, hp - Vector3(0, 0.22, 0), Vector3(0.24, 0.05, 0.24))
	kit.cyl(iron, hp - Vector3(0, 0.45, 0), hp - Vector3(0, 0.22, 0), 0.05, 0.08, 8)
	return kit.xf * hp


## 木条长椅，正面朝局部 +Z
static func bench(kit: MeshKit, pos: Vector3, yaw: float) -> void:
	kit.push_at(pos, yaw)
	var wood := Mats.m("wood")
	var iron := Mats.m("iron")
	for i in 3:
		kit.box(wood, Vector3(0, 0.45, -0.13 + i * 0.13), Vector3(1.8, 0.04, 0.11))
	for i in 2:
		kit.box_xf(wood, Transform3D(Basis(Vector3.RIGHT, -0.18), Vector3(0, 0.62 + i * 0.16, -0.25 - i * 0.03)), Vector3(1.8, 0.11, 0.035))
	for sx in [-0.75, 0.75]:
		kit.box(iron, Vector3(sx, 0.22, 0), Vector3(0.05, 0.44, 0.45))
		kit.box(iron, Vector3(sx, 0.6, -0.27), Vector3(0.05, 0.45, 0.05))
	kit.pop()


## 自行车棚 + 一排自行车，开口朝 +Z
static func bike_shed(kit: MeshKit, center: Vector3, length: float, rng: RandomNumberGenerator) -> void:
	kit.push_at(center)
	var post := Mats.m("post_gray")
	var n := maxi(1, int(length / 3.0))
	for i in n + 1:
		var x := -length * 0.5 + length * i / n
		kit.box(post, Vector3(x, 1.2, -1.2), Vector3(0.1, 2.4, 0.1))
	kit.box_xf(Mats.m("metal_roof"), Transform3D(Basis(Vector3.RIGHT, 0.12), Vector3(0, 2.45, -0.2)), Vector3(length + 0.4, 0.06, 2.6))
	kit.box(post, Vector3(0, 2.35, -1.2), Vector3(length, 0.12, 0.12))
	var cols := [Color("c0392b"), Color("2c3e50"), Color("ecf0f1"), Color("27ae60"), Color("8e44ad"), Color("f1c40f"), Color("7f8c8d"), Color("e67e22")]
	var nb := int(length / 0.72)
	for i in nb:
		if rng.randf() < 0.25:
			continue
		var x := -length * 0.5 + 0.4 + i * 0.72
		bicycle(kit, Vector3(x, 0, -0.1 + rng.randf_range(-0.1, 0.1)), PI * 0.5 + rng.randf_range(-0.06, 0.06), cols[rng.randi() % cols.size()])
	kit.pop()


## 日式通勤自行车（带车筐），车头朝局部 +X
static func bicycle(kit: MeshKit, pos: Vector3, yaw: float, col: Color) -> void:
	kit.push_at(pos, yaw)
	var rub := Mats.m("rubber")
	var paint := Mats.m("bike_paint")
	var metal := Mats.m("frame")
	var r := 0.33
	for wx in [-0.52, 0.52]:
		var c := Vector3(wx, r, 0)
		var seg := 14
		for i in seg:
			var a0 := TAU * i / seg
			var a1 := TAU * (i + 1) / seg
			kit.cyl(rub, c + Vector3(cos(a0), sin(a0), 0) * r, c + Vector3(cos(a1), sin(a1), 0) * r, 0.022, 0.022, 4, false)
		kit.cyl(metal, c + Vector3(0, 0, -0.03), c + Vector3(0, 0, 0.03), 0.04, 0.04, 6)
	var bb := Vector3(-0.05, 0.3, 0)
	var seat := Vector3(-0.17, 0.82, 0)
	var head := Vector3(0.36, 0.78, 0)
	kit.cyl(paint, Vector3(-0.52, r, 0), bb, 0.018, 0.018, 5, false, col)
	kit.cyl(paint, bb, seat, 0.02, 0.02, 5, false, col)
	kit.cyl(paint, bb, head, 0.022, 0.022, 5, false, col)
	kit.cyl(paint, seat + Vector3(0, -0.05, 0), Vector3(-0.52, r, 0), 0.015, 0.015, 5, false, col)
	kit.cyl(paint, head, Vector3(0.52, r, 0), 0.018, 0.018, 5, false, col)
	kit.cyl(metal, head, head + Vector3(-0.05, 0.14, 0), 0.015, 0.015, 5, false)
	kit.cyl(metal, head + Vector3(-0.05, 0.14, -0.26), head + Vector3(-0.05, 0.14, 0.26), 0.014, 0.014, 5, false)
	kit.box(rub, seat + Vector3(0, 0.03, 0), Vector3(0.22, 0.05, 0.1))
	kit.box(Mats.m("chainlink_silver"), head + Vector3(0.2, -0.02, 0), Vector3(0.3, 0.22, 0.32))
	kit.pop()


## 自动贩卖机，正面朝局部 +Z，返回补光灯位置（kit 根坐标）
static func vending(kit: MeshKit, pos: Vector3, yaw: float, col: Color) -> Vector3:
	kit.push_at(pos, yaw)
	var body := Mats.m("vending_body")
	kit.box(body, Vector3(0, 0.93, 0), Vector3(0.98, 1.86, 0.72), col)
	kit.box(Mats.m("vending_panel"), Vector3(0, 1.32, 0.365), Vector3(0.84, 0.86, 0.02))
	var cans := [Color("e74c3c"), Color("3498db"), Color("f1c40f"), Color("2ecc71"), Color("ecf0f1"), Color("e67e22"), Color("9b59b6")]
	for row in 3:
		for c in 6:
			var cc: Color = cans[(row * 7 + c * 3) % cans.size()]
			kit.box(body, Vector3(-0.33 + c * 0.132, 1.06 + row * 0.27, 0.38), Vector3(0.07, 0.15, 0.02), cc)
	kit.box(Mats.m("door"), Vector3(0, 0.3, 0.37), Vector3(0.62, 0.2, 0.02))
	kit.box(Mats.m("door"), Vector3(0.36, 0.75, 0.37), Vector3(0.12, 0.28, 0.02))
	kit.box(body, Vector3(0, 1.8, 0.37), Vector3(0.9, 0.08, 0.02), col.darkened(0.35))
	var light: Vector3 = kit.xf * Vector3(0, 1.3, 0.9)
	kit.pop()
	return light


## 电线杆。rot 为朝向：横担沿局部 X，电线沿局部 Z，路灯挑臂伸向局部 +X。
## 返回 {"wires": 挂点数组, "light": 路灯位置}（kit 根坐标）
static func power_pole(kit: MeshKit, base: Vector3, h: float, rot: float, rng: RandomNumberGenerator, street_light := false) -> Dictionary:
	kit.push_at(base, rot)
	var iron := Mats.m("iron")
	kit.cyl(Mats.m("pole_concrete"), Vector3.ZERO, Vector3(0, h, 0), 0.17, 0.12, 10)
	var arm1 := Vector3(0, h - 0.5, 0)
	var arm2 := Vector3(0, h - 1.5, 0)
	kit.box(iron, arm1, Vector3(1.7, 0.09, 0.09))
	kit.box(iron, arm2, Vector3(1.3, 0.09, 0.09))
	var attach := [arm1 + Vector3(-0.75, 0.14, 0), arm1 + Vector3(0.75, 0.14, 0), arm2 + Vector3(-0.55, 0.14, 0), arm2 + Vector3(0.55, 0.14, 0)]
	var wires := []
	for p in attach:
		kit.cyl(Mats.m("water_tank"), p - Vector3(0, 0.12, 0), p, 0.045, 0.03, 6)
		wires.append(kit.xf * p)
	if rng.randf() < 0.35:
		kit.cyl(Mats.m("post_gray"), Vector3(0, h - 3.7, 0.42), Vector3(0, h - 2.7, 0.42), 0.28, 0.28, 10)
	var light := Vector3.ZERO
	if street_light:
		kit.cyl(iron, Vector3(0, 6.1, 0), Vector3(1.3, 6.55, 0), 0.035, 0.035, 6, false)
		kit.box(Mats.m("lamp_led"), Vector3(1.4, 6.5, 0), Vector3(0.5, 0.07, 0.22))
		light = kit.xf * Vector3(1.4, 6.3, 0)
	kit.pop()
	return {"wires": wires, "light": light}


## 一根下垂的电线
static func wire(kit: MeshKit, a: Vector3, b: Vector3, sag: float) -> void:
	var mat := Mats.m("wire")
	var n := 10
	var prev := a
	for i in range(1, n + 1):
		var t := float(i) / n
		var p := a.lerp(b, t) - Vector3(0, sag * 4.0 * t * (1.0 - t), 0)
		kit.cyl(mat, prev, p, 0.015, 0.015, 3, false)
		prev = p


## 两层小民居（双坡屋顶），正面朝局部 +Z
static func house(kit: MeshKit, pos: Vector3, yaw: float, rng: RandomNumberGenerator) -> void:
	kit.push_at(pos, yaw)
	var walls := ["house_beige", "house_white", "house_gray", "house_blue", "house_brown"]
	var roofs := ["roof_slate", "roof_brown", "roof_red", "roof_blue"]
	var wall := Mats.m(walls[rng.randi() % walls.size()])
	var roof := Mats.m(roofs[rng.randi() % roofs.size()])
	var w := rng.randf_range(7.0, 9.5)
	var d := rng.randf_range(6.5, 8.0)
	var fh := 2.8
	var floors := 2
	var H := floors * fh
	kit.box(wall, Vector3(0, H * 0.5, 0), Vector3(w, H, d))
	kit.box(Mats.m("plinth"), Vector3(0, 0.2, 0), Vector3(w + 0.08, 0.4, d + 0.08), Color.WHITE, true)
	var rise := d * 0.3
	var ang := atan2(rise, d * 0.5)
	var slen := Vector2(d * 0.5, rise).length() + 0.6
	for sgn in [-1.0, 1.0]:
		var down := Vector3(0, -sin(ang), cos(ang) * sgn)
		var c := Vector3(0, H + rise * 0.5 + 0.08, sgn * d * 0.25) + down * 0.3
		kit.box_xf(roof, Transform3D(Basis(Vector3.RIGHT, sgn * ang), c), Vector3(w + 0.7, 0.14, slen))
		kit.face(wall, PackedVector3Array([Vector3(sgn * w * 0.5, H, -d * 0.5), Vector3(sgn * w * 0.5, H, d * 0.5), Vector3(sgn * w * 0.5, H + rise, 0)]), Vector3(sgn, 0, 0))
	kit.box(roof, Vector3(0, H + rise + 0.12, 0), Vector3(w + 0.75, 0.12, 0.3))
	kit.push(Transform3D(Basis(), Vector3(0, 0, d * 0.5)))
	for f in floors:
		for k in [-1.0, 1.0]:
			if f == 0 and k > 0.0:
				continue
			var wx: float = k * w * 0.24
			School.window(kit, wx - 0.75, wx + 0.75, f * fh + 0.85, f * fh + 2.15, 2, _house_glass(rng), rng, true)
	kit.box(Mats.m("door"), Vector3(w * 0.24, 1.05, 0.03), Vector3(0.95, 2.1, 0.06))
	kit.box(Mats.m("band"), Vector3(w * 0.24, 2.3, 0.35), Vector3(1.4, 0.08, 0.7))
	if rng.randf() < 0.6:
		kit.box(Mats.m("frame"), Vector3(-w * 0.24, fh + 0.05, 0.45), Vector3(2.4, 0.1, 0.9))
		kit.box(Mats.m("bars"), Vector3(-w * 0.24, fh + 0.55, 0.88), Vector3(2.4, 0.9, 0.01))
	kit.pop()
	kit.push(Transform3D(Basis(Vector3.UP, PI), Vector3(0, 0, -d * 0.5)))
	for f in floors:
		School.window(kit, -0.6, 0.6, f * fh + 1.0, f * fh + 2.0, 2, _house_glass(rng), rng, false)
	kit.pop()
	kit.pop()


static func _house_glass(rng: RandomNumberGenerator) -> Material:
	return Mats.m("window_house") if rng.randf() < 0.5 else Mats.m("glass")


## 混凝土砌块矮墙
static func block_wall(kit: MeshKit, a: Vector3, b: Vector3, h := 1.3) -> void:
	var dv := b - a
	var length := dv.length()
	if length < 0.05:
		return
	var dir := dv / length
	var basis := Basis(Vector3.UP, atan2(-dir.z, dir.x))
	var mid := (a + b) * 0.5
	kit.box_xf(Mats.m("block_wall"), Transform3D(basis, mid + Vector3(0, h * 0.5, 0)), Vector3(length, h, 0.15))
	kit.box_xf(Mats.m("concrete"), Transform3D(basis, mid + Vector3(0, h + 0.03, 0)), Vector3(length, 0.06, 0.2))


## 校园围墙：矮墙 + 铁栏杆
static func campus_wall(kit: MeshKit, a: Vector3, b: Vector3) -> void:
	var dv := b - a
	var length := dv.length()
	var dir := dv / length
	var basis := Basis(Vector3.UP, atan2(-dir.z, dir.x))
	var mid := (a + b) * 0.5
	kit.box_xf(Mats.m("concrete"), Transform3D(basis, mid + Vector3(0, 0.5, 0)), Vector3(length, 1.0, 0.3))
	kit.box_xf(Mats.m("band"), Transform3D(basis, mid + Vector3(0, 1.04, 0)), Vector3(length, 0.08, 0.36))
	kit.box_xf(Mats.m("bars"), Transform3D(basis, mid + Vector3(0, 1.6, 0)), Vector3(length, 1.05, 0.01))
	kit.box_xf(Mats.m("iron"), Transform3D(basis, mid + Vector3(0, 2.14, 0)), Vector3(length, 0.05, 0.05))
	var n := maxi(1, int(length / 3.0))
	for i in n + 1:
		var p := a + dir * (length * i / n)
		kit.box(Mats.m("concrete"), p + Vector3(0, 0.6, 0), Vector3(0.4, 1.2, 0.4))
		kit.box(Mats.m("iron"), p + Vector3(0, 1.65, 0), Vector3(0.06, 1.1, 0.06))


## 校门：两根石门柱（顶上有门灯）+ 收起的伸缩门。通道沿 X 轴，校外在 -X 一侧。
## 返回名牌正面中心和门灯位置（kit 根坐标）
static func gate(kit: MeshKit, pos: Vector3, opening: float) -> Dictionary:
	kit.push_at(pos)
	var stone := Mats.m("stone")
	var band := Mats.m("band")
	var iron := Mats.m("iron")
	var hz := opening * 0.5
	var lamps := []
	for sz in [-1.0, 1.0]:
		var z: float = sz * (hz + 0.6)
		kit.box(stone, Vector3(0, 1.45, z), Vector3(1.1, 2.9, 1.1))
		kit.box(band, Vector3(0, 2.99, z), Vector3(1.3, 0.18, 1.3))
		kit.box(Mats.m("lamp_glass"), Vector3(0, 3.3, z), Vector3(0.34, 0.4, 0.34))
		kit.box(iron, Vector3(0, 3.53, z), Vector3(0.46, 0.06, 0.46))
		kit.box(iron, Vector3(0, 3.1, z), Vector3(0.4, 0.04, 0.4))
		lamps.append(kit.xf * Vector3(0, 3.3, z))
	var plate_z := hz + 0.6
	kit.box(Mats.m("plate_wood"), Vector3(-0.58, 1.65, plate_z), Vector3(0.05, 1.9, 0.48))
	kit.box(iron, Vector3(-0.565, 1.65, plate_z), Vector3(0.04, 1.98, 0.54))
	var gz := -(hz + 2.0)
	kit.box(Mats.m("bars"), Vector3(0.6, 0.85, gz), Vector3(0.36, 1.3, 1.6))
	kit.box(Mats.m("frame"), Vector3(0.6, 1.53, gz), Vector3(0.4, 0.06, 1.7))
	kit.box(Mats.m("frame"), Vector3(0.6, 0.2, gz), Vector3(0.4, 0.06, 1.7))
	var plate: Vector3 = kit.xf * Vector3(-0.61, 1.65, plate_z)
	kit.pop()
	return {"plate": plate, "lamps": lamps}


## 花坛：混凝土围边 + 泥土 + 一丛丛开花的小灌木（交叉面片，近看也不会像方块）
static func flower_bed(kit: MeshKit, center: Vector3, size: Vector2, rng: RandomNumberGenerator, density := 5.0) -> void:
	var c := Mats.m("concrete")
	var hx := size.x * 0.5
	var hz := size.y * 0.5
	kit.box(c, center + Vector3(0, 0.2, hz), Vector3(size.x + 0.3, 0.4, 0.15))
	kit.box(c, center + Vector3(0, 0.2, -hz), Vector3(size.x + 0.3, 0.4, 0.15))
	kit.box(c, center + Vector3(hx, 0.2, 0), Vector3(0.15, 0.4, size.y))
	kit.box(c, center + Vector3(-hx, 0.2, 0), Vector3(0.15, 0.4, size.y))
	kit.box(Mats.m("soil"), center + Vector3(0, 0.17, 0), Vector3(size.x, 0.34, size.y), Color.WHITE, true)
	var palette := [Color("f7b2c4"), Color("fbe38e"), Color("ffffff"), Color("c9a3e8"), Color("ef6f6c"), Color("ffb36b"), Color("f49ac1")]
	var bush := Mats.m("flower_bush")
	var n := int(size.x * size.y * density)
	for i in n:
		var p := center + Vector3(rng.randf_range(-hx + 0.2, hx - 0.2), 0.34, rng.randf_range(-hz + 0.2, hz - 0.2))
		var s := rng.randf_range(0.32, 0.5)
		var col: Color = palette[rng.randi() % palette.size()]
		if rng.randf() < 0.2:
			col = Color(0.32, 0.5, 0.26)
		col.a = rng.randf()
		var yaw0 := rng.randf() * PI
		for k in 3:
			kit.card(bush, p + Vector3(0, s * 0.42, 0), Basis(Vector3.UP, yaw0 + k * PI / 3.0), s, Vector3.UP, col)


## 修剪过的绿篱，顶上随机加一些凸起让轮廓不那么死板
static func hedge_row(kit: MeshKit, a: Vector3, b: Vector3, h: float, w: float, rng: RandomNumberGenerator) -> void:
	var dv := b - a
	var length := dv.length()
	if length < 0.1:
		return
	var dir := dv / length
	var basis := Basis(Vector3.UP, atan2(-dir.z, dir.x))
	var hedge := Mats.m("hedge")
	kit.box_xf(hedge, Transform3D(basis, (a + b) * 0.5 + Vector3(0, h * 0.5, 0)), Vector3(length, h, w))
	var n := int(length / 0.7)
	for i in n:
		var s := rng.randf_range(0.35, 0.6)
		var p := a + dir * (length * (i + 0.5) / n) + Vector3(0, h - s * 0.2, 0)
		kit.box_xf(hedge, Transform3D(basis.rotated(Vector3.UP, rng.randf_range(-0.3, 0.3)), p), Vector3(s, s * 0.5, minf(s, w * 0.9)))


## 旗杆，返回旗子左上角附近的挂点
static func flagpole(kit: MeshKit, base: Vector3) -> Vector3:
	kit.box(Mats.m("stone"), base + Vector3(0, 0.15, 0), Vector3(1.2, 0.3, 1.2))
	kit.cyl(Mats.m("frame"), base + Vector3(0, 0.3, 0), base + Vector3(0, 11.0, 0), 0.075, 0.045, 10)
	kit.cyl(Mats.m("bronze"), base + Vector3(0, 11.0, 0), base + Vector3(0, 11.18, 0), 0.09, 0.09, 8)
	return kit.xf * (base + Vector3(0, 10.6, 0))


## 足球门，球门口朝局部 +X
static func soccer_goal(kit: MeshKit, pos: Vector3, yaw: float) -> void:
	kit.push_at(pos, yaw)
	var white := Mats.m("goal_white")
	var w := 7.32
	var h := 2.44
	var d := 1.8
	for sz in [-1.0, 1.0]:
		kit.cyl(white, Vector3(0, 0, sz * w * 0.5), Vector3(0, h, sz * w * 0.5), 0.06, 0.06, 8)
		kit.cyl(white, Vector3(0, h, sz * w * 0.5), Vector3(-d, 0, sz * w * 0.5), 0.03, 0.03, 6, false)
	kit.cyl(white, Vector3(0, h, -w * 0.5), Vector3(0, h, w * 0.5), 0.06, 0.06, 8)
	kit.cyl(white, Vector3(-d, 0.03, -w * 0.5), Vector3(-d, 0.03, w * 0.5), 0.03, 0.03, 6, false)
	var net := Mats.m("net_white")
	kit.face(net, PackedVector3Array([Vector3(0, h, -w * 0.5), Vector3(0, h, w * 0.5), Vector3(-d, 0, w * 0.5), Vector3(-d, 0, -w * 0.5)]), Vector3(-h, d, 0).normalized())
	for sz in [-1.0, 1.0]:
		kit.face(net, PackedVector3Array([Vector3(0, 0, sz * w * 0.5), Vector3(0, h, sz * w * 0.5), Vector3(-d, 0, sz * w * 0.5)]), Vector3(0, 0, sz))
	kit.pop()


## 椭圆跑道形的环带（直道长 straight，内外半径 r0 / r1），straight = 0 时就是圆环
static func stadium_ring(kit: MeshKit, mat: Material, c: Vector3, straight: float, r0: float, r1: float, y: float, arc_seg := 28) -> void:
	var base: Array[Vector2] = []
	var dirs: Array[Vector2] = []
	for i in arc_seg + 1:
		var a := lerpf(-PI * 0.5, PI * 0.5, float(i) / arc_seg)
		base.append(Vector2(straight * 0.5, 0.0))
		dirs.append(Vector2(cos(a), sin(a)))
	for i in arc_seg + 1:
		var a := lerpf(PI * 0.5, PI * 1.5, float(i) / arc_seg)
		base.append(Vector2(-straight * 0.5, 0.0))
		dirs.append(Vector2(cos(a), sin(a)))
	var n := base.size()
	for i in n:
		var j := (i + 1) % n
		var a0 := base[i] + dirs[i] * r0
		var a1 := base[i] + dirs[i] * r1
		var b0 := base[j] + dirs[j] * r0
		var b1 := base[j] + dirs[j] * r1
		if a0.distance_to(b0) < 0.0001 and a1.distance_to(b1) < 0.0001:
			continue
		kit.face(mat, PackedVector3Array([
			Vector3(c.x + a0.x, c.y + y, c.z + a0.y), Vector3(c.x + a1.x, c.y + y, c.z + a1.y),
			Vector3(c.x + b1.x, c.y + y, c.z + b1.y), Vector3(c.x + b0.x, c.y + y, c.z + b0.y),
		]), Vector3.UP)


## 高架露天泳池（日本学校很常见）：混凝土平台 + 25m 泳池 + 泳道绳 + 出发台 + 扶梯 + 围网 + 楼梯 + 更衣室
static func pool(kit: MeshKit, center: Vector3, rng: RandomNumberGenerator) -> void:
	kit.push_at(center)
	var conc := Mats.m("concrete")
	var band := Mats.m("band")
	var tile := Mats.m("pool_tile")
	var frame := Mats.m("frame")
	var deck_h := 1.2
	var L := 25.0
	var W := 12.5
	var m := 2.5
	var bx := L * 0.5
	var bz := W * 0.5
	var pl := L + m * 2.0
	var pw := W + m * 2.0
	# 甲板（围着池子的一圈平台）
	kit.box(conc, Vector3(0, deck_h * 0.5, bz + m * 0.5), Vector3(pl, deck_h, m))
	kit.box(conc, Vector3(0, deck_h * 0.5, -bz - m * 0.5), Vector3(pl, deck_h, m))
	kit.box(conc, Vector3(bx + m * 0.5, deck_h * 0.5, 0), Vector3(m, deck_h, W))
	kit.box(conc, Vector3(-bx - m * 0.5, deck_h * 0.5, 0), Vector3(m, deck_h, W))
	# 池底、池壁瓷砖、池边压顶
	kit.box(tile, Vector3(0, 0.1, 0), Vector3(L, 0.2, W))
	for sgn in [-1.0, 1.0]:
		kit.box(tile, Vector3(0, deck_h * 0.5, sgn * (bz - 0.02)), Vector3(L, deck_h, 0.04))
		kit.box(tile, Vector3(sgn * (bx - 0.02), deck_h * 0.5, 0), Vector3(0.04, deck_h, W))
		kit.box(band, Vector3(0, deck_h + 0.03, sgn * (bz + 0.15)), Vector3(L + 0.6, 0.06, 0.3))
		kit.box(band, Vector3(sgn * (bx + 0.15), deck_h + 0.03, 0), Vector3(0.3, 0.06, W))
	# 水面
	var wy := deck_h - 0.15
	kit.face(Mats.m("water"), PackedVector3Array([Vector3(-bx, wy, -bz), Vector3(bx, wy, -bz), Vector3(bx, wy, bz), Vector3(-bx, wy, bz)]), Vector3.UP)
	# 泳道绳（蓝白相间的浮子）
	var lanes := 6
	var lw := W / lanes
	var rope := Mats.m("lane_rope")
	for i in range(1, lanes):
		var z := -bz + i * lw
		var seg := 25
		for k in seg:
			var x0 := -bx + L * k / seg
			var col := Color("2f6fd0") if int(k / 3) % 2 == 0 else Color("f2f2f2")
			kit.cyl(rope, Vector3(x0, wy + 0.02, z), Vector3(x0 + L / seg, wy + 0.02, z), 0.05, 0.05, 6, false, col)
	# 出发台
	for i in lanes:
		var z := -bz + (i + 0.5) * lw
		kit.box(band, Vector3(-bx - 0.45, deck_h + 0.35, z), Vector3(0.5, 0.7, 0.5))
		kit.box(Mats.m("door"), Vector3(-bx - 0.45, deck_h + 0.71, z), Vector3(0.5, 0.02, 0.5))
	# 扶梯
	for sgn in [-1.0, 1.0]:
		var z: float = sgn * (bz - 1.6)
		for dz in [-0.25, 0.25]:
			kit.cyl(frame, Vector3(bx - 0.12, wy - 0.6, z + dz), Vector3(bx - 0.12, deck_h + 0.7, z + dz), 0.025, 0.025, 6, false)
			kit.cyl(frame, Vector3(bx - 0.12, deck_h + 0.7, z + dz), Vector3(bx + 0.35, deck_h + 0.7, z + dz), 0.025, 0.025, 6, false)
			kit.cyl(frame, Vector3(bx + 0.35, deck_h + 0.7, z + dz), Vector3(bx + 0.35, deck_h, z + dz), 0.025, 0.025, 6, false)
	# 围网（北侧留出楼梯口）
	var post := Mats.m("post_green")
	var net := Mats.m("chainlink")
	var ex := pl * 0.5 - 0.1
	var ez := pw * 0.5 - 0.1
	School.fence_line(kit, Vector3(-ex, deck_h, ez), Vector3(ex, deck_h, ez), 2.0, 2.5, post, net, 0.04)
	School.fence_line(kit, Vector3(-ex, deck_h, -ez), Vector3(-ex, deck_h, ez), 2.0, 2.5, post, net, 0.04)
	School.fence_line(kit, Vector3(ex, deck_h, -ez), Vector3(ex, deck_h, ez), 2.0, 2.5, post, net, 0.04)
	School.fence_line(kit, Vector3(-ex, deck_h, -ez), Vector3(-ex + 2.0, deck_h, -ez), 2.0, 2.5, post, net, 0.04)
	School.fence_line(kit, Vector3(-ex + 4.0, deck_h, -ez), Vector3(ex, deck_h, -ez), 2.0, 2.5, post, net, 0.04)
	# 上平台的楼梯
	for i in 6:
		var hgt := 0.2 * (i + 1)
		kit.box(conc, Vector3(-ex + 3.0, hgt * 0.5, -pw * 0.5 - 1.8 + i * 0.3 + 0.15), Vector3(1.8, hgt, 0.3))
	# 更衣室
	var cx := pl * 0.5 + 3.5
	kit.box(Mats.m("wall_gym"), Vector3(cx, 1.6, 0), Vector3(6.0, 3.2, 8.0))
	kit.box(Mats.m("metal_roof"), Vector3(cx, 3.27, 0), Vector3(6.4, 0.14, 8.4))
	kit.push(Transform3D(Basis(Vector3.UP, PI), Vector3(cx, 0, -4.0)))
	kit.box(Mats.m("door"), Vector3(-1.2, 1.05, 0.02), Vector3(1.0, 2.1, 0.04))
	kit.box(Mats.m("door"), Vector3(1.2, 1.05, 0.02), Vector3(1.0, 2.1, 0.04))
	School.window(kit, -2.6, -1.9, 2.2, 2.8, 1, Mats.m("glass"), rng, false)
	School.window(kit, 1.9, 2.6, 2.2, 2.8, 1, Mats.m("glass"), rng, false)
	kit.pop()
	kit.pop()
