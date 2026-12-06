extends SceneTree
## 把 Godot 里搭好的整个校园导出成 glb + JSON，给网页版（web/）用。
## 用法：godot --headless --path . --script res://tools/web/export_web.gd -- <输出目录>
## 着色器材质会换成同名的普通材质（名字 = Mats 里的材质 id），网页端按名字重建外观。

var main: Node
var frames := 0
var out_dir := ""


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	out_dir = args[0] if args.size() > 0 else "web_out"
	DirAccess.make_dir_recursive_absolute(out_dir)
	main = load("res://main.tscn").instantiate()
	root.add_child(main)


func _process(_delta: float) -> bool:
	frames += 1
	if frames < 3:
		return false
	_export()
	return true


func _export() -> void:
	var campus: Node3D = main.get_node("Campus")
	var info := {"lamps": [], "route": [], "shots": [], "clock": [], "sign": []}
	for l in campus.lamp_lights:
		info["lamps"].append([l.global_position.x, l.global_position.y, l.global_position.z, l.light_color.to_html(false), float(l.get_meta("base_energy", 1.0)), l.omni_range])
	for p in campus.route:
		info["route"].append([p.x, p.y, p.z])
	for s in campus.shots:
		var d := {"name": s["name"], "fov": s.get("fov", 50.0)}
		for k in ["from", "to", "look_from", "look_to"]:
			var v: Vector3 = s[k]
			d[k] = [v.x, v.y, v.z]
		info["shots"].append(d)
	var ch: Node3D = campus.clock_hour
	info["clock"] = [ch.global_position.x, ch.global_position.y, ch.global_position.z - 0.04]
	var flag_pos := Vector3.ZERO
	# 去掉网页端自己重建的东西：灯光、文字、钟面指针、旗子、远山
	for c in campus.get_children():
		if c is OmniLight3D or c is Label3D:
			if c is Label3D:
				info["sign"].append({"text": c.text, "pos": [c.global_position.x, c.global_position.y, c.global_position.z], "yaw": c.rotation.y, "size": c.font_size * c.pixel_size})
			c.free()
		elif c is Node3D and (c.name == "ClockFace" or c.name == "Flag"):
			if c.name == "Flag":
				flag_pos = c.global_position
			c.free()
		elif c is Node3D and c.get_child_count() == 1 and c.get_child(0) is MeshInstance3D and (c.get_child(0) as MeshInstance3D).mesh is BoxMesh:
			c.free()
		elif c is MeshInstance3D and (c as MeshInstance3D).mesh is SphereMesh:
			info.get_or_add("hills", []).append([c.position.x, c.position.y, c.position.z, c.scale.x, c.scale.y, c.scale.z])
			c.free()
	info["flag"] = [flag_pos.x, flag_pos.y, flag_pos.z]
	_proxy_materials(campus)
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	var err := doc.append_from_scene(campus, st)
	if err == OK:
		err = doc.write_to_filesystem(st, out_dir.path_join("campus.glb"))
	print("glb export: ", error_string(err))
	var f := FileAccess.open(out_dir.path_join("scene.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify(info))
	f.close()
	print("json ok, lamps=", info["lamps"].size())


func _proxy_materials(n: Node) -> void:
	var mi := n as MeshInstance3D
	if mi and mi.mesh:
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i)
			mi.set_surface_override_material(i, _proxy(m))
		mi.material_override = null
	for c in n.get_children():
		_proxy_materials(c)


var _proxies := {}

func _proxy(m: Material) -> Material:
	if m == null:
		return null
	if _proxies.has(m):
		return _proxies[m]
	var p := StandardMaterial3D.new()
	p.resource_name = m.resource_name if m.resource_name != "" else "unnamed"
	if m is BaseMaterial3D:
		var b := m as BaseMaterial3D
		p.albedo_color = b.albedo_color
		p.roughness = b.roughness
		p.metallic = b.metallic
		if b.emission_enabled:
			p.emission_enabled = true
			p.emission = b.emission
		if b.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			p.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	elif m is ShaderMaterial:
		var sm := m as ShaderMaterial
		for key in ["albedo", "color_a", "color", "wall", "base_color"]:
			var v = sm.get_shader_parameter(key)
			if v is Color:
				p.albedo_color = v
				break
	_proxies[m] = p
	return p
