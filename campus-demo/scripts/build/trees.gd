@tool
extends RefCounted
## 程序化树：递归分枝的树干 + 一簇簇面片组成的树冠。
## 树冠面片用 alpha scissor 镂空，所以能在地上投出斑驳的树影。

const Mats := preload("res://scripts/mats.gd")
const MeshKit := preload("res://scripts/mesh_kit.gd")


## kind: "sakura" 樱花（低矮、横向舒展）/ "green" 绿树（高、偏竖直）
static func tree(pos: Vector3, seed_value: int, kind := "sakura", scale := 1.0) -> MeshInstance3D:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var kit := MeshKit.new()
	var bark := Mats.m("bark")
	var sakura := kind == "sakura"
	var ends: Array[Vector3] = []
	var trunk_h := (rng.randf_range(1.5, 2.2) if sakura else rng.randf_range(2.6, 3.6)) * scale
	var r0 := (0.2 if sakura else 0.24) * scale
	var lean := Vector3(rng.randf_range(-0.12, 0.12), 1.0, rng.randf_range(-0.12, 0.12)).normalized()
	var top := lean * trunk_h
	kit.cyl(bark, Vector3(0, -0.1, 0), top, r0 * 1.3, r0, 8, false)
	var limbs := rng.randi_range(3, 5)
	var off := rng.randf() * TAU
	for i in limbs:
		var ang := off + TAU * i / limbs + rng.randf_range(-0.35, 0.35)
		var up := rng.randf_range(0.45, 0.85) if sakura else rng.randf_range(1.1, 1.9)
		var dir := Vector3(cos(ang), up, sin(ang)).normalized()
		var length := (rng.randf_range(2.0, 2.9) if sakura else rng.randf_range(2.0, 2.8)) * scale
		_branch(kit, bark, top, dir, length, r0 * 0.72, 2, rng, ends, sakura)
	# 树冠中心和半径：用于“球形法线”和内外明暗
	var center := Vector3.ZERO
	for e in ends:
		center += e
	center /= maxf(1.0, float(ends.size()))
	var crown_r := 0.5
	for e in ends:
		crown_r = maxf(crown_r, e.distance_to(center))
	crown_r += 1.0 * scale
	var leaf := Mats.m("sakura" if sakura else "leaf_green")
	for e in ends:
		_cluster(kit, leaf, e, rng.randf_range(0.95, 1.4) * scale, rng.randi_range(26, 34), rng, center, crown_r)
	var mi := kit.build("Tree")
	mi.position = pos
	return mi


static func _branch(kit: MeshKit, bark: Material, start: Vector3, dir: Vector3, length: float, radius: float, depth: int, rng: RandomNumberGenerator, ends: Array[Vector3], sakura: bool) -> void:
	var segs := 3
	var p := start
	var d := dir
	var r := radius
	for s in segs:
		var jitter := Vector3(rng.randf_range(-0.28, 0.28), rng.randf_range(-0.12, 0.18), rng.randf_range(-0.28, 0.28))
		if sakura:
			jitter.y -= 0.06 * s
		d = (d + jitter).normalized()
		var q := p + d * (length / segs)
		var r2 := r * 0.78
		kit.cyl(bark, p, q, r, r2, 6 if r > 0.05 else 4, false)
		p = q
		r = r2
		if depth == 0 and s >= 1:
			ends.append(p)
	if depth == 0:
		return
	var kids := rng.randi_range(2, 3)
	for k in kids:
		var rv := Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1))
		var side := d.cross(rv)
		if side.length_squared() < 0.0001:
			side = d.cross(Vector3.RIGHT)
		side = side.normalized()
		var nd := d.rotated(side, rng.randf_range(0.35, 0.85))
		nd = (nd + Vector3(0, 0.1 if sakura else 0.25, 0)).normalized()
		_branch(kit, bark, p, nd, length * rng.randf_range(0.55, 0.72), r * 0.9, depth - 1, rng, ends, sakura)


## 一簇树叶 / 花：随机朝向的面片，法线指向树冠外侧（让树冠像一团体积而不是一堆纸片）
## 顶点色：r 随机值，g 外侧程度（内侧更暗），b 受风程度
static func _cluster(kit: MeshKit, mat: Material, c: Vector3, radius: float, count: int, rng: RandomNumberGenerator, crown_c: Vector3, crown_r: float) -> void:
	for i in count:
		var o := Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.55, 0.8), rng.randf_range(-1, 1))
		if o.length() > 1.0:
			o = o.normalized() * rng.randf_range(0.3, 1.0)
		var p := c + o * radius
		var size := rng.randf_range(0.42, 0.68) * radius
		var basis := Basis.from_euler(Vector3(rng.randf() * TAU, rng.randf() * TAU, rng.randf() * TAU))
		var rel := p - crown_c
		var nrm := rel.normalized() if rel.length() > 0.01 else Vector3.UP
		nrm = (nrm + Vector3(0, 0.35, 0)).normalized()
		var outer := clampf(rel.length() / crown_r, 0.0, 1.0)
		kit.card(mat, p, basis, size, nrm, Color(rng.randf(), outer, clampf(rel.length() / 3.0, 0.2, 1.0), 1.0))
