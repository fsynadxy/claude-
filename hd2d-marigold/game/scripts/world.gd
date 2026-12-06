extends Node3D
## Turns the Blender diorama (assets/models/town.gltf) into the playable town:
## pixel-art texture filtering, foliage / water shaders, lamp lights, smoke,
## the fountain, grass tufts and the gameplay objects placed at Marker_* empties.

const FlowerPickup := preload("res://scripts/flower_pickup.gd")
const FOLIAGE := preload("res://shaders/foliage.gdshader")
const WATER := preload("res://shaders/water.gdshader")
const GRASS := preload("res://shaders/grass.gdshader")

# painted ground texture extents (Blender X/Y, see blender/layout.py)
const MAP_X0 := -40.0
const MAP_Y1 := 24.0
const PX_PER_M := 32.0

@onready var town: Node3D = $Town

var interactables: Array = []          # [{id: String, pos: Vector3, radius: float}]
var flowers: Array = []                # FlowerPickup nodes
var lamp_lights: Array[OmniLight3D] = []
var tree_lights: Array[OmniLight3D] = []
var tree_lantern_points: Array[Vector3] = []
var player_start := Vector3.ZERO
var altar_point := Vector3.ZERO
var altar_top := Vector3.ZERO
var tree_top := Vector3.ZERO
var lantern_material: BaseMaterial3D
var window_material: BaseMaterial3D
var lamp_material: BaseMaterial3D
var sails: Node3D
var occluders: Array[MeshInstance3D] = []
var _mat_cache := {}

const OCCLUDER_NAMES := ["HouseW1", "HouseW2", "Inn", "HouseE2", "Farmhouse", "BellTower", "Windmill",
		"WindmillSails", "FestivalTree", "MarketStall", "Well", "InnSign", "TreeLanterns"]


func _ready() -> void:
	_process_meshes()
	_process_markers()
	sails = town.find_child("WindmillSails", true, false)
	for mi in town.find_children("*", "MeshInstance3D", true, false):
		var n := String(mi.name)
		if n in OCCLUDER_NAMES or (n.begins_with("Tree") and n.substr(4).is_valid_int()):
			occluders.append(mi)
	_scatter_grass.call_deferred()


func _process(delta: float) -> void:
	if sails:
		sails.rotate_object_local(Vector3(0, 0, 1), -0.45 * delta)


# ------------------------------------------------------------------ materials
func _process_meshes() -> void:
	for node in town.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var nm := String(mi.name)
		if nm.begins_with("Water"):
			mi.material_override = _water_material(nm.contains("Fountain"))
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		if nm.begins_with("Ground") or nm.begins_with("Terrace") or nm.begins_with("Countryside"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if nm.begins_with("Forest"):
			mi.visibility_range_end = 95.0
		var mesh := mi.mesh
		if mesh == null:
			continue
		for s in mesh.get_surface_count():
			var m := mesh.surface_get_material(s)
			if m:
				var conv := _convert(m)
				if conv != m:
					mesh.surface_set_material(s, conv)


func _convert(m: Material) -> Material:
	var key := m.get_instance_id()
	if _mat_cache.has(key):
		return _mat_cache[key]
	var out: Material = m
	if m is BaseMaterial3D:
		var bm := m as BaseMaterial3D
		var n := String(bm.resource_name)
		bm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC
		if n.begins_with("leaves_"):
			var sm := ShaderMaterial.new()
			sm.shader = FOLIAGE
			sm.set_shader_parameter("albedo_tex", bm.albedo_texture)
			sm.resource_name = n
			out = sm
		elif n == "window":
			bm.emission_enabled = true
			bm.emission_texture = bm.albedo_texture
			bm.emission = Color(1, 1, 1)
			bm.emission_energy_multiplier = 0.55
			window_material = bm
		elif n == "lamp_glass":
			bm.emission_enabled = true
			bm.emission = Color(1.0, 0.72, 0.4)
			bm.emission_energy_multiplier = 3.5
			lamp_material = bm
		elif n == "lantern_paper":
			bm.emission_enabled = true
			bm.emission_texture = bm.albedo_texture
			bm.emission = Color(1.0, 0.7, 0.42)
			bm.emission_energy_multiplier = 0.0
			lantern_material = bm
		elif n == "gold":
			bm.metallic_specular = 0.8
	_mat_cache[key] = out
	return out


func _water_material(fountain: bool) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = WATER
	if fountain:
		sm.set_shader_parameter("flow", Vector2(0.06, 0.04))
		sm.set_shader_parameter("depth_scale", 0.4)
		sm.set_shader_parameter("foam_width", 0.06)
	return sm


# ------------------------------------------------------------------ markers
func _process_markers() -> void:
	for node in town.find_children("Marker_*", "Node3D", true, false):
		var n := String(node.name).trim_prefix("Marker_")
		var p: Vector3 = (node as Node3D).global_position
		if n.begins_with("Lamp_"):
			_add_lamp(p)
		elif n.begins_with("Smoke_"):
			var s := FX.chimney_smoke()
			add_child(s)
			s.global_position = p
		elif n.begins_with("Flower_"):
			var f := FlowerPickup.new()
			f.id = int(n.trim_prefix("Flower_"))
			add_child(f)
			f.global_position = p
			flowers.append(f)
		elif n.begins_with("Sign_"):
			interactables.append({id = "sign_" + n.trim_prefix("Sign_"), pos = p, radius = 1.5})
		elif n.begins_with("Door_"):
			interactables.append({id = "door_" + n.trim_prefix("Door_"), pos = p, radius = 1.4})
		elif n.begins_with("TreeLantern_"):
			var l := OmniLight3D.new()
			l.light_color = Color(1.0, 0.66, 0.36)
			l.light_energy = 0.0
			l.omni_range = 4.5
			l.visible = false
			add_child(l)
			l.global_position = p
			tree_lights.append(l)
			tree_lantern_points.append(p)
		elif n == "FountainSpout":
			var fs := FX.fountain_spray()
			add_child(fs)
			fs.global_position = p
		elif n == "Altar":
			altar_point = p
			interactables.append({id = "altar", pos = p, radius = 1.7})
		elif n == "AltarTop":
			altar_top = p
		elif n == "PlayerStart":
			player_start = p
		elif n in ["Well", "Stall", "Scarecrow"]:
			interactables.append({id = n.to_lower(), pos = p, radius = 1.4})
	tree_top = altar_top + Vector3(0, 4.5, -2.9)


func _add_lamp(p: Vector3) -> void:
	var l := OmniLight3D.new()
	l.light_color = Color(1.0, 0.7, 0.4)
	l.light_energy = 0.9
	l.omni_range = 6.5
	l.omni_attenuation = 1.4
	add_child(l)
	l.global_position = p
	lamp_lights.append(l)


# ------------------------------------------------------------------ grass
func _scatter_grass() -> void:
	await get_tree().physics_frame
	await get_tree().physics_frame
	var tex: Texture2D = load("res://assets/textures/ground_map.png")
	var img := tex.get_image()
	if img.is_compressed():
		img.decompress()
	var space := get_world_3d().direct_space_state
	var rng := RandomNumberGenerator.new()
	rng.seed = 1234
	var xforms: Array[Transform3D] = []
	var custom: Array[Color] = []
	var q := PhysicsRayQueryParameters3D.new()
	for i in 14000:
		var x := rng.randf_range(-34.0, 34.0)
		var z := rng.randf_range(-23.8, 29.5)
		var px := int((x - MAP_X0) * PX_PER_M)
		var py := int((MAP_Y1 + z) * PX_PER_M)
		if px < 0 or py < 0 or px >= img.get_width() or py >= img.get_height():
			continue
		var c := img.get_pixel(px, py)
		if not (c.g - c.b > 0.15 and c.r < c.g + 0.08):
			continue
		q.from = Vector3(x, 30.0, z)
		q.to = Vector3(x, -5.0, z)
		var hit := space.intersect_ray(q)
		if hit.is_empty():
			continue
		var col: Node = hit.collider
		var owner_name := String(col.get_parent().name) if col.get_parent() else ""
		if not (owner_name.begins_with("Ground") or owner_name.begins_with("Terrace")):
			continue
		var s := rng.randf_range(0.75, 1.3)
		var b := Basis.from_scale(Vector3(s * (1 if rng.randf() < 0.5 else -1), s * rng.randf_range(0.85, 1.2), s))
		xforms.append(Transform3D(b, hit.position + Vector3(0, -0.02, 0)))
		var r := rng.randf()
		var variant := 0.0 if r < 0.55 else (0.25 if r < 0.67 else (0.5 if r < 0.77 else 0.75))
		custom.append(Color(variant, rng.randf(), 0, 0))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	var quad := QuadMesh.new()
	quad.size = Vector2(0.5, 0.5)
	quad.center_offset = Vector3(0, 0.25, 0)
	mm.mesh = quad
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
		mm.set_instance_custom_data(i, custom[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	var sm := ShaderMaterial.new()
	sm.shader = GRASS
	sm.set_shader_parameter("tufts", load("res://assets/sprites/fx/grass_tufts.png"))
	mmi.material_override = sm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	print("grass tufts: ", xforms.size())


# ------------------------------------------------------------------ occlusion
## Fade buildings and trees that stand between the camera and the heroine.
func update_occlusion(cam: Camera3D, player_pos: Vector3, delta: float) -> void:
	var head := player_pos + Vector3(0, 0.9, 0)
	var ps := cam.unproject_position(head)
	var prect := Rect2(ps - Vector2(60, 110), Vector2(120, 200))
	var player_d := cam.global_position.distance_to(head)
	for mi in occluders:
		var aabb: AABB = mi.global_transform * mi.get_aabb()
		var target := 0.0
		if aabb.get_center().z > player_pos.z + 0.5 and cam.global_position.distance_to(aabb.get_center()) < player_d:
			var r := Rect2(cam.unproject_position(aabb.position), Vector2.ZERO)
			for i in 8:
				r = r.expand(cam.unproject_position(aabb.get_endpoint(i)))
			if r.intersects(prect):
				target = 0.8
		mi.transparency = lerpf(mi.transparency, target, clampf(delta * 6.0, 0.0, 1.0))


# ------------------------------------------------------------------ queries
func nearest_interactable(pos: Vector3):
	var best = null
	var best_d := 1e9
	for it in interactables:
		var d := Vector2(pos.x - it.pos.x, pos.z - it.pos.z).length()
		if d < it.radius and absf(pos.y - it.pos.y) < 1.8 and d < best_d:
			best = it
			best_d = d
	return best
