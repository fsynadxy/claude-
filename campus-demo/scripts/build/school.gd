@tool
extends RefCounted
## 校舍生成
##
## 板式教学楼（阳台 / 壁柱 / 窗框 / 窗帘 / 屋顶铁丝网和水箱）、中央钟楼、
## 二层连廊、拱顶体育馆、风雨连廊。
## 约定：局部坐标里建筑正面朝 +Z，地面 y = 0，单位米。

const Mats := preload("res://scripts/mats.gd")
const MeshKit := preload("res://scripts/mesh_kit.gd")

const FH := 3.7        # 层高
const INSET := 0.3     # 玻璃面相对外墙面的退进（窗洞的进深）
const BALC := 1.35     # 阳台进深（从外墙面算）
const SILL := 0.95     # 窗台高
const HEAD := 3.0      # 窗顶高（相对楼面）
const PARAPET := 1.0   # 女儿墙高


## 一栋板楼。o 的可选键：
##   L 长, D 进深, floors 层数, bay 开间, wall 墙面材质名, seed 随机种子, lit 夜间亮灯比例,
##   balcony_front / balcony_back 是否有阳台, skip_front / skip_back 跳过的 X 区间（被别的体块挡住）,
##   roof_fence 屋顶铁丝网, penthouse_x 楼梯间位置, water_tank / tank_x 水箱, ac_units 空调外机数量
static func block(kit: MeshKit, o: Dictionary) -> void:
	var L: float = o.get("L", 60.0)
	var D: float = o.get("D", 12.0)
	var F: int = o.get("floors", 3)
	var wall := Mats.m(o.get("wall", "wall_cream"))
	var rng := RandomNumberGenerator.new()
	rng.seed = int(o.get("seed", 1))
	var H := F * FH
	# 芯体：玻璃贴在芯体表面，外墙构件再往外凸出 INSET，窗洞自然就有进深和阴影
	kit.box(wall, Vector3(0, H * 0.5, 0), Vector3(L, H, D - INSET * 2.0))
	kit.box(Mats.m("plinth"), Vector3(0, 0.22, 0), Vector3(L + 0.12, 0.44, D + 0.12), Color.WHITE, true)
	kit.push(Transform3D(Basis(), Vector3(0, 0, D * 0.5 - INSET)))
	_facade(kit, o, L, F, wall, bool(o.get("balcony_front", false)), o.get("skip_front", []), rng)
	kit.pop()
	kit.push(Transform3D(Basis(Vector3.UP, PI), Vector3(0, 0, -(D * 0.5 - INSET))))
	_facade(kit, o, L, F, wall, bool(o.get("balcony_back", false)), o.get("skip_back", []), rng)
	kit.pop()
	for sgn in [-1.0, 1.0]:
		kit.push(Transform3D(Basis(Vector3.UP, sgn * PI * 0.5), Vector3(sgn * L * 0.5, 0, 0)))
		_end_wall(kit, D, F, wall, rng, float(o.get("lit", 0.5)))
		kit.pop()
	_roof(kit, o, L, D, H, wall, rng)


## 一侧立面。局部坐标：玻璃面在 z = 0，外墙面在 z = INSET
static func _facade(kit: MeshKit, o: Dictionary, L: float, F: int, wall: Material, balcony: bool, skip: Array, rng: RandomNumberGenerator) -> void:
	var bay: float = o.get("bay", 8.0)
	var lit: float = o.get("lit", 0.5)
	var nb := maxi(1, roundi(L / bay))
	var bw := L / nb
	var band := Mats.m("band")
	var H := F * FH
	var pd := INSET + 0.18
	for b in nb:
		var x0 := -L * 0.5 + b * bw
		var x1 := x0 + bw
		if _skipped(x0, x1, skip):
			continue
		var p0 := 0.7 if b == 0 else 0.35
		var p1 := 0.7 if b == nb - 1 else 0.35
		var wx0 := x0 + p0
		var wx1 := x1 - p1
		var w := wx1 - wx0
		var cx := (wx0 + wx1) * 0.5
		var bc := (x0 + x1) * 0.5
		# 壁柱，一直通到女儿墙顶，形成竖向节奏
		kit.box(wall, Vector3(x0 + p0 * 0.5, (H + PARAPET) * 0.5, pd * 0.5), Vector3(p0, H + PARAPET, pd))
		kit.box(wall, Vector3(x1 - p1 * 0.5, (H + PARAPET) * 0.5, pd * 0.5), Vector3(p1, H + PARAPET, pd))
		for f in F:
			var y0 := f * FH
			kit.box(wall, Vector3(cx, y0 + SILL * 0.5, INSET * 0.5), Vector3(w, SILL, INSET))
			kit.box(wall, Vector3(cx, y0 + (HEAD + FH) * 0.5, INSET * 0.5), Vector3(w, FH - HEAD, INSET))
			window(kit, wx0, wx1, y0 + SILL, y0 + HEAD, 4, pick_glass(rng, lit), rng)
			if f >= 1:
				if balcony:
					_balcony(kit, x0, x1, y0, b > 0)
				else:
					kit.box(band, Vector3(bc, y0, (INSET + 0.22) * 0.5), Vector3(bw, 0.3, INSET + 0.22))
		# 檐口 + 女儿墙 + 压顶
		kit.box(band, Vector3(bc, H, (INSET + 0.3) * 0.5), Vector3(bw, 0.36, INSET + 0.3))
		kit.box(wall, Vector3(cx, H + PARAPET * 0.5, INSET * 0.5), Vector3(w, PARAPET, INSET))
		kit.box(band, Vector3(bc, H + PARAPET + 0.05, (INSET + 0.24) * 0.5), Vector3(bw, 0.1, INSET + 0.24))


static func _skipped(x0: float, x1: float, skip: Array) -> bool:
	for r in skip:
		if x1 > float(r[0]) + 0.01 and x0 < float(r[1]) - 0.01:
			return true
	return false


## 通长阳台：楼板 + 实心栏板 + 金属压顶 + 教室之间的隔板
static func _balcony(kit: MeshKit, x0: float, x1: float, y0: float, divider: bool) -> void:
	var band := Mats.m("band")
	var bw := x1 - x0
	var bc := (x0 + x1) * 0.5
	var depth := INSET + BALC
	kit.box(band, Vector3(bc, y0 - 0.14, depth * 0.5), Vector3(bw, 0.28, depth))
	kit.box(band, Vector3(bc, y0 + 0.4, depth - 0.08), Vector3(bw, 1.1, 0.16))
	kit.box(Mats.m("frame"), Vector3(bc, y0 + 0.975, depth - 0.08), Vector3(bw, 0.05, 0.2))
	if divider:
		kit.box(Mats.m("partition"), Vector3(x0, y0 + 1.0, INSET + (BALC - 0.16) * 0.5), Vector3(0.06, 2.0, BALC - 0.16))


## 一樘窗：玻璃 + 铝框 + 竖梃 + 横档 + 随机拉开的窗帘。
## 局部坐标：玻璃贴在 z = 0 平面上，窗框往 +Z 凸出
static func window(kit: MeshKit, x0: float, x1: float, y0: float, y1: float, panes: int, glass: Material, rng: RandomNumberGenerator, curtains := true) -> void:
	var frame := Mats.m("frame")
	var w := x1 - x0
	var h := y1 - y0
	var cx := (x0 + x1) * 0.5
	var cy := (y0 + y1) * 0.5
	kit.box(glass, Vector3(cx, cy, 0.01), Vector3(w, h, 0.02))
	var fd := 0.07
	var ft := 0.06
	kit.box(frame, Vector3(cx, y0 + ft * 0.5, fd * 0.5), Vector3(w, ft, fd))
	kit.box(frame, Vector3(cx, y1 - ft * 0.5, fd * 0.5), Vector3(w, ft, fd))
	kit.box(frame, Vector3(x0 + ft * 0.5, cy, fd * 0.5), Vector3(ft, h, fd))
	kit.box(frame, Vector3(x1 - ft * 0.5, cy, fd * 0.5), Vector3(ft, h, fd))
	var ty := y1
	if h > 1.2:
		ty = y1 - minf(0.6, h * 0.28)
		kit.box(frame, Vector3(cx, ty, fd * 0.5), Vector3(w, 0.045, fd))
	for i in range(1, panes):
		kit.box(frame, Vector3(x0 + w * i / panes, cy, fd * 0.5), Vector3(0.045, h, fd))
	if not curtains:
		return
	var lit := glass != Mats.m("glass")
	var cur := Mats.m("curtain_lit") if lit else Mats.m("curtain")
	var pw := w / panes
	for i in panes:
		if rng.randf() > 0.4:
			continue
		var cw := pw * rng.randf_range(0.3, 0.95)
		var px0 := x0 + pw * i
		var ccx := px0 + cw * 0.5 if rng.randf() < 0.5 else px0 + pw - cw * 0.5
		kit.box(cur, Vector3(ccx, (y0 + ty) * 0.5, 0.025), Vector3(cw - 0.05, ty - y0 - 0.08, 0.01))


## 随机决定这间教室夜里亮不亮灯（日光灯偏冷白，少数暖光）
static func pick_glass(rng: RandomNumberGenerator, lit: float) -> Material:
	var r := rng.randf()
	if r < lit * 0.78:
		return Mats.m("glass_cool")
	if r < lit:
		return Mats.m("glass_warm")
	return Mats.m("glass")


## 山墙（建筑两端）。局部坐标：墙外表面在 z = 0，x 方向是原建筑的进深
static func _end_wall(kit: MeshKit, D: float, F: int, wall: Material, rng: RandomNumberGenerator, lit: float) -> void:
	var band := Mats.m("band")
	var H := F * FH
	for f in F:
		var y0 := f * FH
		window(kit, -0.9, 0.9, y0 + SILL, y0 + HEAD, 2, pick_glass(rng, lit), rng, false)
		if f >= 1:
			kit.box(band, Vector3(0, y0, 0.0), Vector3(D, 0.3, 0.24))
	kit.box(band, Vector3(0, H, 0.0), Vector3(D + 0.3, 0.36, 0.3))
	kit.box(wall, Vector3(0, H + PARAPET * 0.5, -INSET * 0.5), Vector3(D - INSET * 2.0, PARAPET, INSET))
	kit.box(band, Vector3(0, H + PARAPET + 0.05, -INSET * 0.5 + 0.06), Vector3(D, 0.1, INSET + 0.24))
	kit.cyl(Mats.m("frame"), Vector3(D * 0.5 - 1.0, 0.0, 0.14), Vector3(D * 0.5 - 1.0, H + 0.2, 0.14), 0.055, 0.055, 6)


## 屋顶：防水层、铁丝网、楼梯间、水箱、空调外机
static func _roof(kit: MeshKit, o: Dictionary, L: float, D: float, H: float, wall: Material, rng: RandomNumberGenerator) -> void:
	var band := Mats.m("band")
	var iron := Mats.m("iron")
	kit.box(Mats.m("roof_concrete"), Vector3(0, H + 0.05, 0), Vector3(L - 0.3, 0.1, D - INSET * 2.0 - 0.02), Color.WHITE, true)
	if bool(o.get("roof_fence", false)):
		var y := H + 0.1
		var ix := L * 0.5 - 0.55
		var iz := D * 0.5 - 0.55
		var post := Mats.m("post_gray")
		var net := Mats.m("chainlink_silver")
		fence_line(kit, Vector3(-ix, y, iz), Vector3(ix, y, iz), 2.6, 2.5, post, net)
		fence_line(kit, Vector3(-ix, y, -iz), Vector3(ix, y, -iz), 2.6, 2.5, post, net)
		fence_line(kit, Vector3(-ix, y, -iz), Vector3(-ix, y, iz), 2.6, 2.5, post, net)
		fence_line(kit, Vector3(ix, y, -iz), Vector3(ix, y, iz), 2.6, 2.5, post, net)
	# 楼梯间（屋顶出入口）
	var px: float = o.get("penthouse_x", L * 0.5 - 8.0)
	kit.box(wall, Vector3(px, H + 1.6, -0.6), Vector3(5.0, 3.2, 4.6))
	kit.box(band, Vector3(px, H + 3.27, -0.6), Vector3(5.4, 0.14, 5.0))
	kit.box(Mats.m("door"), Vector3(px - 1.0, H + 1.15, 1.71), Vector3(1.0, 2.1, 0.04))
	kit.box(band, Vector3(px - 1.0, H + 2.4, 1.95), Vector3(1.6, 0.08, 0.5))
	# 水箱
	if bool(o.get("water_tank", true)):
		var tx: float = o.get("tank_x", -L * 0.5 + 6.0)
		for lx in [-1.0, 1.0]:
			for lz in [-1.0, 1.0]:
				kit.box(iron, Vector3(tx + lx * 1.15, H + 0.85, lz * 0.85), Vector3(0.12, 1.5, 0.12))
		kit.box(iron, Vector3(tx, H + 1.62, 0), Vector3(2.7, 0.08, 2.1))
		kit.box(Mats.m("water_tank"), Vector3(tx, H + 2.7, 0), Vector3(2.5, 2.06, 1.9))
		for k in 3:
			kit.box(Mats.m("frame"), Vector3(tx, H + 1.98 + k * 0.7, 0), Vector3(2.54, 0.05, 1.94))
	# 空调外机
	for i in int(o.get("ac_units", 4)):
		var ax := rng.randf_range(-L * 0.4, L * 0.4)
		kit.box(Mats.m("water_tank"), Vector3(ax, H + 0.48, -D * 0.5 + 1.6), Vector3(0.9, 0.75, 0.4))
		kit.box(iron, Vector3(ax + 0.2, H + 0.5, -D * 0.5 + 1.39), Vector3(0.42, 0.42, 0.02))


## 一段铁丝网：立柱 + 上下横杆 + 网片
static func fence_line(kit: MeshKit, a: Vector3, b: Vector3, h: float, spacing: float, post: Material, net: Material, post_r := 0.035) -> void:
	var dv := b - a
	var length := dv.length()
	if length < 0.01:
		return
	var dir := dv / length
	var n := maxi(1, ceili(length / spacing))
	for i in n + 1:
		var p := a + dir * (length * i / n)
		kit.cyl(post, p, p + Vector3(0, h + 0.04, 0), post_r, post_r, 6)
	kit.cyl(post, a + Vector3(0, h, 0), b + Vector3(0, h, 0), post_r * 0.75, post_r * 0.75, 6, false)
	kit.cyl(post, a + Vector3(0, 0.08, 0), b + Vector3(0, 0.08, 0), post_r * 0.6, post_r * 0.6, 6, false)
	var mid := (a + b) * 0.5 + Vector3(0, h * 0.5 + 0.04, 0)
	kit.box_xf(net, Transform3D(Basis(Vector3.UP, atan2(-dir.z, dir.x)), mid), Vector3(length, h - 0.08, 0.008))


## 中央钟楼 + 正门。局部坐标：塔正面在 z = zf，背面在 z = zb，h_main 为主楼高度。
## 返回钟面中心、门头招牌位置（局部坐标）
static func clock_tower(kit: MeshKit, zf: float, zb: float, h_main: float, rng: RandomNumberGenerator) -> Dictionary:
	var wall := Mats.m("wall_white")
	var band := Mats.m("band")
	var W := 10.0
	var ht := h_main + 5.4
	var depth := zf - zb
	var cz := (zf + zb) * 0.5
	kit.box(wall, Vector3(0, ht * 0.5, cz), Vector3(W, ht, depth))
	kit.box(Mats.m("plinth"), Vector3(0, 0.22, cz), Vector3(W + 0.12, 0.44, depth + 0.12), Color.WHITE, true)
	for sx in [-1.0, 1.0]:
		kit.box(band, Vector3(sx * (W * 0.5 - 0.2), ht * 0.5, zf - 0.1), Vector3(0.5, ht, 0.4))
	kit.push(Transform3D(Basis(), Vector3(0, 0, zf)))
	# 楼梯间竖向长窗 + 两侧竖向线脚
	for f in range(1, 4):
		window(kit, -1.5, 1.5, f * FH + 0.45, (f + 1) * FH - 0.35, 3, Mats.m("glass"), rng, false)
		kit.box(band, Vector3(0, (f + 1) * FH - 0.17, 0.12), Vector3(3.6, 0.34, 0.24))
	for sx in [-1.0, 1.0]:
		kit.box(band, Vector3(sx * 1.85, (FH + h_main) * 0.5 + 0.1, 0.22), Vector3(0.36, h_main - FH + 0.4, 0.44))
	# 正门：玻璃门 + 雨棚 + 圆柱 + 平台
	window(kit, -3.0, 3.0, 0.0, 2.75, 4, Mats.m("glass_warm"), rng, false)
	kit.box(band, Vector3(0, 3.25, 1.6), Vector3(8.6, 0.32, 3.2))
	for sx in [-3.7, 3.7]:
		kit.cyl(band, Vector3(sx, 0.0, 2.85), Vector3(sx, 3.1, 2.85), 0.16, 0.16, 14)
	kit.box(Mats.m("concrete"), Vector3(0, 0.07, 1.6), Vector3(8.6, 0.14, 3.2))
	# 钟的外圈
	var yc := h_main + 2.6
	kit.cyl(band, Vector3(0, yc, 0.0), Vector3(0, yc, 0.24), 1.6, 1.6, 40)
	kit.pop()
	# 塔身两侧（高出屋面的部分）开窗 + 通风百叶
	for sx in [-1.0, 1.0]:
		kit.push(Transform3D(Basis(Vector3.UP, sx * PI * 0.5), Vector3(sx * W * 0.5, 0, cz)))
		for wz in [-3.2, 0.2]:
			window(kit, wz, wz + 3.0, h_main + 1.3, h_main + 3.6, 3, pick_glass(rng, 0.5), rng, false)
		for k in 4:
			kit.box(band, Vector3(4.6, h_main + 1.5 + k * 0.5, 0.05), Vector3(1.2, 0.08, 0.1))
		kit.pop()
	# 顶部檐口 + 退台 + 避雷针
	kit.box(band, Vector3(0, ht - 0.2, cz), Vector3(W + 0.5, 0.4, depth + 0.5))
	kit.box(wall, Vector3(0, ht + 0.45, cz), Vector3(W - 1.6, 0.9, depth - 1.6))
	kit.box(band, Vector3(0, ht + 0.95, cz), Vector3(W - 1.3, 0.12, depth - 1.3))
	kit.cyl(Mats.m("iron"), Vector3(0, ht + 1.0, cz), Vector3(0, ht + 4.5, cz), 0.06, 0.025, 6)
	return {"clock": Vector3(0, yc, zf + 0.25), "sign": Vector3(0, 3.25, zf + 3.22), "height": ht}


## 二层连廊：从原点沿 -Z 方向延伸 length 米，楼面高 y_floor
static func bridge(kit: MeshKit, length: float, width: float, y_floor: float, rng: RandomNumberGenerator) -> void:
	var wall := Mats.m("wall_white")
	var band := Mats.m("band")
	var cz := -length * 0.5
	kit.box(band, Vector3(0, y_floor - 0.15, cz), Vector3(width + 0.3, 0.3, length))
	kit.box(wall, Vector3(0, y_floor + 0.5, cz), Vector3(width, 1.0, length))
	kit.box(wall, Vector3(0, y_floor + 1.8, cz), Vector3(width - 0.3, 1.6, length))
	kit.box(wall, Vector3(0, y_floor + 2.95, cz), Vector3(width, 0.7, length))
	kit.box(band, Vector3(0, y_floor + 3.36, cz), Vector3(width + 0.3, 0.12, length))
	for sgn in [-1.0, 1.0]:
		kit.push(Transform3D(Basis(Vector3.UP, sgn * PI * 0.5), Vector3(sgn * (width * 0.5 - 0.12), 0, cz)))
		var n := maxi(1, int(length / 2.2))
		var seg := length / n
		for i in n:
			var lx0 := -length * 0.5 + seg * i
			window(kit, lx0 + 0.04, lx0 + seg - 0.04, y_floor + 1.0, y_floor + 2.6, 2, pick_glass(rng, 0.5), rng, false)
		kit.pop()
	for z in [-0.6, cz, -length + 0.6]:
		for sgn in [-1.0, 1.0]:
			kit.box(band, Vector3(sgn * (width * 0.5 - 0.2), (y_floor - 0.3) * 0.5, z), Vector3(0.35, y_floor - 0.3, 0.35))


## 体育馆：W 宽（X 方向），dg 进深（Z 方向），正面朝 +Z，拱顶沿 Z 轴
static func gym(kit: MeshKit, W: float, dg: float, rng: RandomNumberGenerator) -> Dictionary:
	var wall := Mats.m("wall_gym")
	var band := Mats.m("band")
	var hw := 8.6
	kit.box(wall, Vector3(0, hw * 0.5, 0), Vector3(W, hw, dg))
	kit.box(Mats.m("plinth"), Vector3(0, 0.6, 0), Vector3(W + 0.14, 1.2, dg + 0.14), Color.WHITE, true)
	var nz := maxi(2, int(dg / 4.0))
	for sgn in [-1.0, 1.0]:
		for i in nz + 1:
			var z := -dg * 0.5 + dg * i / nz
			kit.box(band, Vector3(sgn * (W * 0.5 + 0.12), hw * 0.5, z), Vector3(0.3, hw, 0.5))
		kit.push(Transform3D(Basis(Vector3.UP, sgn * PI * 0.5), Vector3(sgn * W * 0.5, 0, 0)))
		for i in nz:
			var lx0 := -dg * 0.5 + dg * i / nz + 0.4
			var lx1 := lx0 + dg / nz - 0.8
			window(kit, lx0, lx1, 5.4, 7.9, 3, pick_glass(rng, 0.6), rng, false)
			window(kit, lx0, lx1, 1.5, 2.2, 3, Mats.m("glass"), rng, false)
		kit.pop()
	_vault(kit, W, dg, hw, 3.8, 28)
	# 正面：入口 + 雨棚 + 高窗 + 山墙圆窗
	kit.push(Transform3D(Basis(), Vector3(0, 0, dg * 0.5)))
	window(kit, -4.5, 4.5, 0.0, 2.8, 6, Mats.m("glass_warm"), rng, false)
	kit.box(band, Vector3(0, 3.3, 1.45), Vector3(11.5, 0.3, 2.9))
	for sx in [-5.2, 5.2]:
		kit.box(band, Vector3(sx, 1.6, 2.7), Vector3(0.3, 3.2, 0.3))
	for i in 6:
		var x0 := -12.95 + i * 4.5
		window(kit, x0, x0 + 3.4, 4.6, 7.9, 2, pick_glass(rng, 0.6), rng, false)
	kit.cyl(Mats.m("glass"), Vector3(0, hw + 1.7, 0.0), Vector3(0, hw + 1.7, 0.06), 1.0, 1.0, 28)
	kit.cyl(band, Vector3(0, hw + 1.7, -0.02), Vector3(0, hw + 1.7, 0.04), 1.18, 1.18, 28)
	kit.pop()
	kit.push(Transform3D(Basis(Vector3.UP, PI), Vector3(0, 0, -dg * 0.5)))
	window(kit, -2.0, 2.0, 0.0, 2.6, 2, Mats.m("glass"), rng, false)
	kit.pop()
	return {"sign": Vector3(0, 3.3, dg * 0.5 + 2.91)}


## 拱形屋面（圆弧截面沿 Z 拉伸）+ 前后山墙的半月形墙面
static func _vault(kit: MeshKit, W: float, dg: float, hw: float, rise: float, seg: int) -> void:
	var roof := Mats.m("metal_roof")
	var under := Mats.m("band")
	var wall := Mats.m("wall_gym")
	var half := W * 0.5 + 0.7
	var base := hw - 0.35
	var R := (half * half + rise * rise) / (2.0 * rise)
	var yc := base + rise - R
	var th := asin(half / R)
	var t := 0.32
	var zf := dg * 0.5 + 0.7
	var zb := -zf
	var po: Array[Vector2] = []
	var pin: Array[Vector2] = []
	for i in seg + 1:
		var a := lerpf(-th, th, float(i) / seg)
		po.append(Vector2(R * sin(a), yc + R * cos(a)))
		pin.append(Vector2((R - t) * sin(a), yc + (R - t) * cos(a)))
	for i in seg:
		var am := lerpf(-th, th, (i + 0.5) / seg)
		var n := Vector3(sin(am), cos(am), 0)
		var a := po[i]
		var b := po[i + 1]
		var ai := pin[i]
		var bi := pin[i + 1]
		kit.face(roof, PackedVector3Array([Vector3(a.x, a.y, zf), Vector3(b.x, b.y, zf), Vector3(b.x, b.y, zb), Vector3(a.x, a.y, zb)]), n)
		kit.face(under, PackedVector3Array([Vector3(ai.x, ai.y, zf), Vector3(bi.x, bi.y, zf), Vector3(bi.x, bi.y, zb), Vector3(ai.x, ai.y, zb)]), -n)
		kit.face(under, PackedVector3Array([Vector3(a.x, a.y, zf), Vector3(b.x, b.y, zf), Vector3(bi.x, bi.y, zf), Vector3(ai.x, ai.y, zf)]), Vector3.BACK)
		kit.face(under, PackedVector3Array([Vector3(a.x, a.y, zb), Vector3(b.x, b.y, zb), Vector3(bi.x, bi.y, zb), Vector3(ai.x, ai.y, zb)]), Vector3.FORWARD)
	# 檐口端面
	var ends := [[0, Vector3(-cos(th), -sin(th), 0)], [seg, Vector3(cos(th), -sin(th), 0)]]
	for e in ends:
		var a: Vector2 = po[e[0]]
		var ai: Vector2 = pin[e[0]]
		kit.face(under, PackedVector3Array([Vector3(a.x, a.y, zf), Vector3(ai.x, ai.y, zf), Vector3(ai.x, ai.y, zb), Vector3(a.x, a.y, zb)]), e[1])
	# 山墙：墙顶到拱底之间
	var hx := W * 0.5
	var y_edge := yc + sqrt((R - t) * (R - t) - hx * hx)
	for zz in [dg * 0.5, -dg * 0.5]:
		var poly := PackedVector3Array()
		poly.append(Vector3(-hx, hw - 0.5, zz))
		poly.append(Vector3(-hx, y_edge, zz))
		for p in pin:
			if absf(p.x) < hx - 0.01:
				poly.append(Vector3(p.x, p.y, zz))
		poly.append(Vector3(hx, y_edge, zz))
		poly.append(Vector3(hx, hw - 0.5, zz))
		kit.face(wall, poly, Vector3(0, 0, signf(zz)))


## 风雨连廊：a → b，宽 width，檐高 h
static func covered_walk(kit: MeshKit, a: Vector3, b: Vector3, width: float, h: float) -> void:
	var dv := b - a
	var length := dv.length()
	var dir := dv / length
	kit.push(Transform3D(Basis(Vector3.UP, atan2(-dir.z, dir.x)), a))
	kit.box(Mats.m("band"), Vector3(length * 0.5, h, 0), Vector3(length, 0.2, width))
	kit.box(Mats.m("metal_roof"), Vector3(length * 0.5, h + 0.13, 0), Vector3(length, 0.06, width - 0.1))
	var n := maxi(1, int(length / 3.0))
	for i in n + 1:
		var x := length * i / n
		for sgn in [-1.0, 1.0]:
			kit.box(Mats.m("post_gray"), Vector3(x, h * 0.5, sgn * (width * 0.5 - 0.2)), Vector3(0.12, h, 0.12))
	kit.box(Mats.m("concrete"), Vector3(length * 0.5, 0.04, 0), Vector3(length, 0.08, width))
	kit.pop()
