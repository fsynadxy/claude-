@tool
extends RefCounted
## 材质库（Mats）
##
## 场景里所有材质都在这里集中创建并按名字缓存：同名材质只建一次，
## MeshKit 会把同材质的几何体合并成一个 surface，draw call 很少。
## 想换配色就改这里的颜色值。

const PLASTER := "res://shaders/plaster.gdshader"
const PAVING := "res://shaders/paving.gdshader"
const GROUND := "res://shaders/ground.gdshader"
const FOLIAGE := "res://shaders/foliage.gdshader"
const HEDGE := "res://shaders/hedge.gdshader"
const CHAIN := "res://shaders/chainlink.gdshader"
const ROOF := "res://shaders/metal_roof.gdshader"
const CLOCK := "res://shaders/clock.gdshader"
const CITY := "res://shaders/city.gdshader"
const FLAG := "res://shaders/flag.gdshader"
const FLOWERBED := "res://shaders/flowerbed.gdshader"
const WATER := "res://shaders/water.gdshader"
const BUILDING := "res://shaders/building.gdshader"

static var _cache := {}
## 夜里会亮的材质：Material -> [类别, 白天发光强度, 夜间发光强度]
## 类别 "lamp" 跟随路灯开关；"window" 跟随窗户亮灯程度
static var night_glow := {}
## 带 night 参数的 ShaderMaterial（钟面、远景城市）
static var night_shaders: Array[ShaderMaterial] = []
static var _font: SystemFont
static var _serif: SystemFont


static func m(id: String) -> Material:
	if _cache.has(id):
		return _cache[id]
	var mat: Material = _make(id)
	if mat == null:
		push_warning("未知材质：%s" % id)
		mat = _std(Color.MAGENTA)
	mat.resource_name = id
	_cache[id] = mat
	return mat


## 这个名字有没有对应的材质（导入 Blender 模型时按材质名替换用）
static func has(id: String) -> bool:
	if _cache.has(id):
		return true
	var mat: Material = _make(id)
	if mat == null:
		return false
	mat.resource_name = id
	_cache[id] = mat
	return true


## 中文无衬线字体（按顺序找系统里有的）
static func cjk_font() -> SystemFont:
	if _font == null:
		_font = SystemFont.new()
		_font.font_names = PackedStringArray([
			"Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei", "PingFang SC",
			"Hiragino Sans GB", "Noto Sans SC", "WenQuanYi Zen Hei", "sans-serif",
		])
		_font.font_weight = 600
	return _font


## 中文衬线字体（校门名牌用）
static func serif_font() -> SystemFont:
	if _serif == null:
		_serif = SystemFont.new()
		_serif.font_names = PackedStringArray([
			"Noto Serif CJK SC", "Source Han Serif SC", "SimSun", "Songti SC", "STSong",
			"Noto Serif SC", "AR PL UMing CN", "WenQuanYi Zen Hei", "serif",
		])
		_serif.font_weight = 700
	return _serif


static func _std(c: Color, rough := 0.8, metal := 0.0) -> StandardMaterial3D:
	var s := StandardMaterial3D.new()
	s.albedo_color = c
	s.roughness = rough
	s.metallic = metal
	return s


static func _vcol(c: Color, rough := 0.6, metal := 0.0) -> StandardMaterial3D:
	var s := _std(c, rough, metal)
	s.vertex_color_use_as_albedo = true
	s.vertex_color_is_srgb = true
	return s


static func _sh(path: String, params := {}) -> ShaderMaterial:
	var s := ShaderMaterial.new()
	s.shader = load(path)
	for k in params:
		s.set_shader_parameter(k, params[k])
	return s


static func _plaster(c: Color, grime := 0.35, rough := 0.88) -> ShaderMaterial:
	return _sh(PLASTER, {"albedo": c, "grime": grime, "roughness_value": rough})


static func _glow(c: Color, emis: Color, cat: String, day_e: float, night_e: float, rough := 0.3) -> StandardMaterial3D:
	var s := _std(c, rough)
	s.emission_enabled = true
	s.emission = emis
	s.emission_energy_multiplier = day_e
	night_glow[s] = [cat, day_e, night_e]
	return s


static func _glass(emis := Color.BLACK, night_e := 0.0) -> StandardMaterial3D:
	var g := _std(Color("1b242c"), 0.04, 0.25)
	g.metallic_specular = 0.75
	if night_e > 0.0:
		g.emission_enabled = true
		g.emission = emis
		g.emission_energy_multiplier = 0.0
		night_glow[g] = ["window", 0.0, night_e]
	return g


## 透明玻璃：能看见教室里面，同时反射天空
static func _clear_glass() -> StandardMaterial3D:
	var g := _std(Color(0.78, 0.86, 0.9, 0.16), 0.03, 0.0)
	g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	g.metallic_specular = 0.9
	g.cull_mode = BaseMaterial3D.CULL_DISABLED
	return g


static func _ground(a: Color, b: Color, c: Color, scale: float, speckle: float, rough := 0.95) -> ShaderMaterial:
	return _sh(GROUND, {"color_a": a, "color_b": b, "color_c": c, "scale": scale, "speckle": speckle, "roughness_value": rough})


## 地标塔的玻璃幕墙：用城市楼宇着色器的 UV 模式（窗格、夜里亮灯都和普通楼一致）
static func _landmark_glass(wall: Color, tint: float, seed_value: float, style := 3, floor_h := 4.0, bay := 0.04) -> ShaderMaterial:
	return _night_shader(BUILDING, {
		"use_uv": true,
		"uv_params": Vector4(float(style), floor_h, seed_value, tint),
		"uv_wall": Color(wall.r, wall.g, wall.b, bay),
	})


static func _night_shader(path: String, params := {}) -> ShaderMaterial:
	var s := _sh(path, params)
	night_shaders.append(s)
	return s


static func _make(id: String) -> Material:
	match id:
		# —— 墙面 ——
		"wall_cream": return _plaster(Color("eadfca"))
		"wall_white": return _plaster(Color("efece5"), 0.3)
		"wall_gym": return _plaster(Color("ddd8cd"))
		"band": return _plaster(Color("f5f2eb"), 0.18)
		"plinth": return _plaster(Color("8f8c86"), 0.5)
		"concrete": return _plaster(Color("aeaca6"), 0.4)
		"roof_concrete": return _sh(PAVING, {"color_a": Color("a9a8a3"), "color_b": Color("b5b2ab"), "grout_color": Color("7d7b77"), "tile_size": Vector2(0.9, 0.9), "grout_width": 0.02})
		"stone": return _plaster(Color("b9af9c"), 0.35, 0.8)
		"block_wall": return _plaster(Color("a9a69e"), 0.45)
		"pole_concrete": return _plaster(Color("b8b6b0"), 0.3, 0.7)
		"house_beige": return _plaster(Color("ddd0b8"))
		"house_white": return _plaster(Color("ecebe4"))
		"house_gray": return _plaster(Color("bebcb5"))
		"house_blue": return _plaster(Color("b9c6cf"))
		"house_brown": return _plaster(Color("a68f78"))
		"partition": return _std(Color("d6dad8"), 0.5, 0.1)
		# —— 玻璃 / 窗 / 门 ——
		"glass": return _glass()
		"glass_cool": return _glass(Color("e4f0ff"), 1.7)
		"glass_warm": return _glass(Color("ffd8a0"), 1.6)
		"window_house": return _glass(Color("ffcf8f"), 1.6)
		"curtain": return _std(Color("e8e1d0"), 0.95)
		"curtain_lit": return _glow(Color("e8e1d0"), Color("fff0d8"), "window", 0.0, 1.0, 0.95)
		"frame": return _std(Color("b9bdc0"), 0.35, 0.75)
		"door": return _std(Color("3d454c"), 0.45, 0.5)
		"plate_wood": return _std(Color("cdb894"), 0.7)
		# —— 金属 ——
		"iron": return _std(Color("1f2225"), 0.45, 0.6)
		"post_green": return _std(Color("2f5244"), 0.5, 0.45)
		"post_gray": return _std(Color("8d9296"), 0.45, 0.6)
		"wire": return _std(Color("15171a"), 0.6, 0.3)
		"bronze": return _std(Color("8c6a3c"), 0.38, 0.85)
		"water_tank": return _std(Color("d9dcda"), 0.55)
		"goal_white": return _std(Color("f2f2ee"), 0.4)
		"rubber": return _std(Color("1c1c1e"), 0.8)
		"bike_paint": return _vcol(Color.WHITE, 0.35, 0.4)
		# —— 网 / 栏杆 ——
		"chainlink": return _sh(CHAIN, {"color": Color("3e6b56"), "cell": 0.07})
		"chainlink_silver": return _sh(CHAIN, {"color": Color("a7abae"), "cell": 0.06, "metallic_value": 0.7})
		"net_white": return _sh(CHAIN, {"color": Color("ecebe6"), "cell": 0.12, "wire": 0.006, "metallic_value": 0.0})
		"bars": return _sh(CHAIN, {"color": Color("23272b"), "cell": 0.13, "wire": 0.012, "pattern": 1})
		# —— 地面 ——
		"grass": return _ground(Color("5f8a3a"), Color("4c7a2c"), Color("8c9a4c"), 0.25, 0.25)
		"dirt": return _ground(Color("c4ab8a"), Color("b59c7d"), Color("a88d70"), 0.35, 0.18)
		"asphalt": return _ground(Color("44474b"), Color("4d5054"), Color("3a3c40"), 0.4, 0.3, 0.88)
		"track": return _ground(Color("a8553f"), Color("9a4c3a"), Color("8d4636"), 0.5, 0.18, 0.9)
		"soil": return _ground(Color("4d3a2c"), Color("3f2f24"), Color("5a4634"), 1.5, 0.3)
		"paving": return _sh(PAVING, {"color_a": Color("a6a097"), "color_b": Color("b8ad9f"), "grout_color": Color("6e6a64"), "tile_size": Vector2(0.6, 0.3)})
		"paving_plaza": return _sh(PAVING, {"color_a": Color("cbbca8"), "color_b": Color("b7a08a"), "grout_color": Color("7f7468"), "tile_size": Vector2(0.5, 0.5)})
		"sidewalk": return _sh(PAVING, {"color_a": Color("9e9c98"), "color_b": Color("aaa8a4"), "grout_color": Color("75736f"), "tile_size": Vector2(0.3, 0.3)})
		"paint": return _std(Color("eeeee8"), 0.65)
		# —— 植物 ——
		"bark": return _std(Color("3e302b"), 0.95)
		"sakura": return _sh(FOLIAGE, {"color_a": Color("ffe4ee"), "color_b": Color("f6aac4"), "color_dark": Color("e2aec3")})
		"leaf_green": return _sh(FOLIAGE, {"color_a": Color("7aa24e"), "color_b": Color("557f37"), "color_dark": Color("1f3a22"), "puff_cells": 6.0, "puff_size": 0.5, "backlight_amount": 0.4})
		"hedge": return _sh(HEDGE, {})
		"flower": return _vcol(Color.WHITE, 0.6)
		"flower_bush": return _sh(FLOWERBED, {})
		"water": return _sh(WATER, {})
		"pool_tile": return _sh(PAVING, {"color_a": Color("d9eef2"), "color_b": Color("cbe6ec"), "grout_color": Color("9fc3cc"), "tile_size": Vector2(0.25, 0.25)})
		"lane_rope": return _vcol(Color.WHITE, 0.4)
		# —— 屋顶 ——
		"metal_roof": return _sh(ROOF, {"color": Color("566a75")})
		"roof_slate": return _std(Color("424a57"), 0.6, 0.2)
		"roof_brown": return _std(Color("6b4c3b"), 0.75)
		"roof_red": return _std(Color("8d4d40"), 0.7)
		"roof_blue": return _std(Color("415670"), 0.5, 0.3)
		# —— 其它 ——
		"wood": return _std(Color("8b6242"), 0.75)
		"lamp_glass": return _glow(Color("fff3dc"), Color("ffc47e"), "lamp", 0.0, 7.0, 0.3)
		"lamp_led": return _glow(Color("eef3f8"), Color("e6f0ff"), "lamp", 0.0, 6.0, 0.3)
		"vending_body": return _vcol(Color.WHITE, 0.35)
		"vending_panel": return _glow(Color("dfe9f1"), Color("eaf5ff"), "window", 0.6, 2.6, 0.2)
		"clock": return _night_shader(CLOCK)
		"city": return _night_shader(CITY)
		"hill": return _std(Color("5a6b5e"), 1.0)
		"flag": return _sh(FLAG)
		# —— Blender 精细模型用到的材质（室内、细部）——
		"slab": return _plaster(Color("bdbab3"), 0.3)
		"glass_clear": return _clear_glass()
		"sill_white": return _std(Color("f2f0ea"), 0.6)
		"room_wall": return _std(Color("e6e1d6"), 0.85)
		"room_ceiling": return _std(Color("f2f2ef"), 0.9)
		"room_floor": return _std(Color("b08a62"), 0.55)
		"room_wall_lit": return _glow(Color("e6e1d6"), Color("fff6ea"), "window", 0.12, 0.55, 0.85)
		"room_ceiling_lit": return _glow(Color("f2f2ef"), Color("ffffff"), "window", 0.2, 0.9, 0.9)
		"room_floor_lit": return _glow(Color("b08a62"), Color("c9a27a"), "window", 0.08, 0.35, 0.55)
		"ceiling_light": return _glow(Color("f4f6f8"), Color("eef6ff"), "window", 1.4, 4.0, 0.3)
		"ceiling_light_off": return _std(Color("dfe3e6"), 0.3)
		"board_green": return _std(Color("2f4d3c"), 0.75)
		"desk_wood": return _std(Color("c79a68"), 0.6)
		"platform_wood": return _std(Color("9a7350"), 0.65)
		"locker_wood": return _std(Color("c9a77c"), 0.7)
		"locker_shadow": return _std(Color("4a3d30"), 0.9)
		"door_wood": return _std(Color("a07a55"), 0.6)
		"steel_gray": return _std(Color("8a9096"), 0.45, 0.6)
		"steel_white": return _std(Color("e4e5e2"), 0.5, 0.3)
		"door_steel": return _std(Color("6f7f78"), 0.45, 0.4)
		"exit_sign": return _glow(Color("2fbf6a"), Color("3cff8a"), "lamp", 1.2, 3.0, 0.3)
		"ac_unit": return _std(Color("e1e3e0"), 0.5, 0.1)
		"grille": return _std(Color("3a3d40"), 0.6, 0.4)
		"fire_red": return _std(Color("c8322f"), 0.4, 0.1)
		"pipe_cover": return _plaster(Color("d8d0c0"), 0.2, 0.7)
	return null
