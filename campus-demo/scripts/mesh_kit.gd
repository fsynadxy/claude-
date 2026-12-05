@tool
extends RefCounted
## 网格拼装工具（MeshKit）
##
## 把盒子、圆柱、多边形、面片等基础形状按材质合并进一个 ArrayMesh，
## 一整栋楼最后只有几个 surface，draw call 很少。
## 所有形状都在当前变换 xf 下添加，可以用 push() / pop() 嵌套局部坐标系，
## 写法就像“先挪到这栋楼的位置，再按楼内坐标摆东西”。

class Surf:
	var mat: Material
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var tangents := PackedFloat32Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()

# 盒子六个面：[法线, u 轴, v 轴]，满足 u × v = 法线
const _BOX_FACES := [
	[Vector3.RIGHT, Vector3.FORWARD, Vector3.UP],
	[Vector3.LEFT, Vector3.BACK, Vector3.UP],
	[Vector3.UP, Vector3.RIGHT, Vector3.FORWARD],
	[Vector3.DOWN, Vector3.RIGHT, Vector3.BACK],
	[Vector3.BACK, Vector3.RIGHT, Vector3.UP],
	[Vector3.FORWARD, Vector3.LEFT, Vector3.UP],
]

var xf := Transform3D.IDENTITY
var _stack: Array[Transform3D] = []
var _surfs := {}


func push(t: Transform3D) -> void:
	_stack.push_back(xf)
	xf = xf * t


## 平移 + 绕 Y 轴旋转的局部坐标系
func push_at(pos: Vector3, yaw := 0.0) -> void:
	push(Transform3D(Basis(Vector3.UP, yaw), pos))


func pop() -> void:
	xf = _stack.pop_back()


func is_empty() -> bool:
	return _surfs.is_empty()


func _surf(mat: Material) -> Surf:
	var s: Surf = _surfs.get(mat)
	if s == null:
		s = Surf.new()
		s.mat = mat
		_surfs[mat] = s
	return s


func _vw(s: Surf, p: Vector3, n: Vector3, t: Vector3, uv: Vector2, col: Color) -> void:
	s.verts.push_back(p)
	s.normals.push_back(n)
	s.tangents.push_back(t.x)
	s.tangents.push_back(t.y)
	s.tangents.push_back(t.z)
	s.tangents.push_back(1.0)
	s.uvs.push_back(uv)
	s.colors.push_back(col)


# Godot 的正面是顺时针：逆时针给出的 q0..q3 拆成 (q0,q3,q2) (q0,q2,q1)
func _quad_w(s: Surf, q0: Vector3, q1: Vector3, q2: Vector3, q3: Vector3, n: Vector3, u: Vector3, v: Vector3, col: Color) -> void:
	var uv0 := Vector2(q0.dot(u), -q0.dot(v))
	var uv1 := Vector2(q1.dot(u), -q1.dot(v))
	var uv2 := Vector2(q2.dot(u), -q2.dot(v))
	var uv3 := Vector2(q3.dot(u), -q3.dot(v))
	_vw(s, q0, n, u, uv0, col)
	_vw(s, q3, n, u, uv3, col)
	_vw(s, q2, n, u, uv2, col)
	_vw(s, q0, n, u, uv0, col)
	_vw(s, q2, n, u, uv2, col)
	_vw(s, q1, n, u, uv1, col)


## 轴对齐盒子（在当前局部坐标系里），center 为中心点
func box(mat: Material, center: Vector3, size: Vector3, col := Color.WHITE, skip_bottom := false) -> void:
	box_xf(mat, Transform3D(Basis(), center), size, col, skip_bottom)


## 任意变换的盒子：t 为盒子中心的局部变换
func box_xf(mat: Material, t: Transform3D, size: Vector3, col := Color.WHITE, skip_bottom := false) -> void:
	var s := _surf(mat)
	var m := xf * t
	var h := size * 0.5
	for f in _BOX_FACES:
		var n: Vector3 = f[0]
		if skip_bottom and n.y < -0.5:
			continue
		var u: Vector3 = f[1]
		var v: Vector3 = f[2]
		var hn := absf(n.x) * h.x + absf(n.y) * h.y + absf(n.z) * h.z
		var hu := absf(u.x) * h.x + absf(u.y) * h.y + absf(u.z) * h.z
		var hv := absf(v.x) * h.x + absf(v.y) * h.y + absf(v.z) * h.z
		var c := n * hn
		var q0 := m * (c - u * hu - v * hv)
		var q1 := m * (c + u * hu - v * hv)
		var q2 := m * (c + u * hu + v * hv)
		var q3 := m * (c - u * hu + v * hv)
		_quad_w(s, q0, q1, q2, q3, (m.basis * n).normalized(), (m.basis * u).normalized(), (m.basis * v).normalized(), col)


## 两点之间的圆柱 / 圆台（a 端半径 r0，b 端半径 r1）
func cyl(mat: Material, a: Vector3, b: Vector3, r0: float, r1: float, seg := 8, caps := true, col := Color.WHITE) -> void:
	var s := _surf(mat)
	var wa := xf * a
	var wb := xf * b
	var axis := wb - wa
	var length := axis.length()
	if length < 0.0001:
		return
	var d := axis / length
	var sc := xf.basis.get_scale().x
	var rr0 := r0 * sc
	var rr1 := r1 * sc
	var ref := Vector3.UP if absf(d.y) < 0.95 else Vector3.RIGHT
	var e1 := d.cross(ref).normalized()
	var e2 := d.cross(e1)
	var circ := TAU * (rr0 + rr1) * 0.5
	for i in seg:
		var a0 := TAU * float(i) / seg
		var a1 := TAU * float(i + 1) / seg
		var n0 := e1 * cos(a0) + e2 * sin(a0)
		var n1 := e1 * cos(a1) + e2 * sin(a1)
		var t0 := -e1 * sin(a0) + e2 * cos(a0)
		var t1 := -e1 * sin(a1) + e2 * cos(a1)
		var p0 := wa + n0 * rr0
		var p1 := wa + n1 * rr0
		var p2 := wb + n1 * rr1
		var p3 := wb + n0 * rr1
		var u0 := circ * float(i) / seg
		var u1 := circ * float(i + 1) / seg
		_vw(s, p0, n0, t0, Vector2(u0, 0.0), col)
		_vw(s, p3, n0, t0, Vector2(u0, -length), col)
		_vw(s, p2, n1, t1, Vector2(u1, -length), col)
		_vw(s, p0, n0, t0, Vector2(u0, 0.0), col)
		_vw(s, p2, n1, t1, Vector2(u1, -length), col)
		_vw(s, p1, n1, t1, Vector2(u1, 0.0), col)
		if caps:
			_vw(s, wb, d, e1, Vector2(wb.dot(e1), wb.dot(e2)), col)
			_vw(s, p2, d, e1, Vector2(p2.dot(e1), p2.dot(e2)), col)
			_vw(s, p3, d, e1, Vector2(p3.dot(e1), p3.dot(e2)), col)
			_vw(s, wa, -d, e1, Vector2(wa.dot(e1), wa.dot(e2)), col)
			_vw(s, p0, -d, e1, Vector2(p0.dot(e1), p0.dot(e2)), col)
			_vw(s, p1, -d, e1, Vector2(p1.dot(e1), p1.dot(e2)), col)


## 凸多边形面（局部坐标），n 为期望的朝外法线，点的绕向会自动纠正
func face(mat: Material, pts: PackedVector3Array, n: Vector3, col := Color.WHITE) -> void:
	var cnt := pts.size()
	if cnt < 3:
		return
	var s := _surf(mat)
	var p := pts
	if (p[1] - p[0]).cross(p[2] - p[0]).dot(n) < 0.0:
		p = pts.duplicate()
		p.reverse()
	var wn := (xf.basis * n).normalized()
	var wp := PackedVector3Array()
	for q in p:
		wp.push_back(xf * q)
	var wu := (wp[1] - wp[0]).normalized()
	var wv := wn.cross(wu)
	for i in range(1, cnt - 1):
		var a := wp[0]
		var b := wp[i + 1]
		var c := wp[i]
		_vw(s, a, wn, wu, Vector2(a.dot(wu), -a.dot(wv)), col)
		_vw(s, b, wn, wu, Vector2(b.dot(wu), -b.dot(wv)), col)
		_vw(s, c, wn, wu, Vector2(c.dot(wu), -c.dot(wv)), col)


## 树叶 / 花瓣面片：UV 0..1，法线可以指定（比如树冠的球面法线）
func card(mat: Material, center: Vector3, basis: Basis, size: float, normal: Vector3, col: Color) -> void:
	var s := _surf(mat)
	var c := xf * center
	var wr := xf.basis * (basis.x * size * 0.5)
	var wu := xf.basis * (basis.y * size * 0.5)
	var wn := (xf.basis * normal).normalized()
	var t := wr.normalized()
	var q0 := c - wr - wu
	var q1 := c + wr - wu
	var q2 := c + wr + wu
	var q3 := c - wr + wu
	_vw(s, q0, wn, t, Vector2(0, 1), col)
	_vw(s, q3, wn, t, Vector2(0, 0), col)
	_vw(s, q2, wn, t, Vector2(1, 0), col)
	_vw(s, q0, wn, t, Vector2(0, 1), col)
	_vw(s, q2, wn, t, Vector2(1, 0), col)
	_vw(s, q1, wn, t, Vector2(1, 1), col)


## 生成 MeshInstance3D（几何体坐标就是 kit 的根坐标）
func build(node_name := "Mesh") -> MeshInstance3D:
	var mesh := ArrayMesh.new()
	for key in _surfs:
		var s: Surf = _surfs[key]
		if s.verts.is_empty():
			continue
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = s.verts
		arr[Mesh.ARRAY_NORMAL] = s.normals
		arr[Mesh.ARRAY_TANGENT] = s.tangents
		arr[Mesh.ARRAY_TEX_UV] = s.uvs
		arr[Mesh.ARRAY_COLOR] = s.colors
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(mesh.get_surface_count() - 1, s.mat)
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = mesh
	return mi
