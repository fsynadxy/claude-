@tool
extends Node
## 昼夜循环
##
## 按 time_of_day（0~24 小时）在一组“关键帧”之间插值：天空颜色、太阳 / 月亮、
## 环境光、雾、体积雾、曝光、饱和度，以及路灯、教室窗户、钟面的发光。
## 编辑器里选中 DayNight 节点拖动 time_of_day 滑条就能实时预览。

const Mats := preload("res://scripts/mats.gd")

signal time_changed(hour: float)

@export_range(0.0, 24.0, 0.01) var time_of_day := 16.9:
	set(v):
		time_of_day = fposmod(v, 24.0)
		if is_node_ready():
			apply()
## 每秒走多少“游戏小时”（0.05 = 20 秒一小时，一整天 8 分钟）
@export var hours_per_second := 0.05
@export var paused := false
## SDFGI 实时全局光照：反弹光更真实，但显卡更吃力
@export var use_sdfgi := false:
	set(v):
		use_sdfgi = v
		if env:
			env.sdfgi_enabled = v
@export var sun_path: NodePath = ^"../Sun"
@export var world_env_path: NodePath = ^"../WorldEnvironment"

var env: Environment
var sun: DirectionalLight3D
var sky_mat: ShaderMaterial
var lamps: Array[OmniLight3D] = []
var clock_hour: Node3D
var clock_minute: Node3D
## 当前“夜晚程度”（0 白天 ~ 1 深夜），给粒子等其它系统用
var night_factor := 0.0

var _keys: Array = []
var _cloud := 0.0


func _ready() -> void:
	_build_keys()
	_setup()
	apply()


func _process(delta: float) -> void:
	if Engine.is_editor_hint() or env == null:
		return
	_cloud += delta * 0.006
	sky_mat.set_shader_parameter("cloud_offset", _cloud)
	if not paused:
		time_of_day += delta * hours_per_second


# ---------------------------------------------------------------- 初始化

func _setup() -> void:
	var we := get_node_or_null(world_env_path) as WorldEnvironment
	sun = get_node_or_null(sun_path) as DirectionalLight3D
	if we == null or sun == null:
		push_warning("DayNight：找不到 WorldEnvironment 或 Sun 节点")
		return
	sky_mat = ShaderMaterial.new()
	sky_mat.shader = preload("res://shaders/sky.gdshader")
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	sky.radiance_size = Sky.RADIANCE_SIZE_256

	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	# 屏幕空间环境光遮蔽 / 间接光 / 反射
	env.ssao_enabled = true
	env.ssao_radius = 1.4
	env.ssao_intensity = 1.8
	env.ssao_power = 1.3
	env.ssao_detail = 0.6
	env.ssao_light_affect = 0.1
	env.ssil_enabled = true
	env.ssil_radius = 4.0
	env.ssil_intensity = 0.9
	env.ssr_enabled = true
	env.ssr_max_steps = 56
	env.ssr_fade_in = 0.15
	env.ssr_fade_out = 2.0
	env.ssr_depth_tolerance = 0.25
	env.sdfgi_enabled = use_sdfgi
	# 辉光（路灯、窗户、夕阳的泛光）
	env.glow_enabled = true
	env.glow_normalized = false
	env.glow_intensity = 0.8
	env.glow_strength = 1.0
	env.glow_bloom = 0.04
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	env.glow_hdr_threshold = 1.0
	env.glow_hdr_scale = 2.0
	var levels := [0.0, 0.0, 1.0, 0.8, 0.6, 0.35, 0.0]
	for i in levels.size():
		env.set_glow_level(i, levels[i])
	# 距离雾（空气透视）+ 体积雾（光柱、灯晕）
	# 用“按深度”的雾：近处校园干净，几公里外的城市和远山才慢慢淡进天色里
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_depth_begin = 40.0
	env.fog_depth_end = 8500.0
	env.fog_depth_curve = 0.55
	env.fog_aerial_perspective = 0.55
	env.fog_sky_affect = 0.25
	env.fog_sun_scatter = 0.25
	env.volumetric_fog_enabled = true
	env.volumetric_fog_anisotropy = 0.45
	env.volumetric_fog_length = 90.0
	env.volumetric_fog_detail_spread = 1.8
	env.volumetric_fog_ambient_inject = 0.35
	env.volumetric_fog_sky_affect = 0.0
	env.volumetric_fog_temporal_reprojection_enabled = true
	# 调色
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.06
	we.environment = env

	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 140.0
	sun.directional_shadow_split_1 = 0.06
	sun.directional_shadow_split_2 = 0.16
	sun.directional_shadow_split_3 = 0.42
	sun.directional_shadow_blend_splits = true
	sun.light_angular_distance = 0.5
	sun.shadow_blur = 1.0
	sun.light_volumetric_fog_energy = 1.0


# ---------------------------------------------------------------- 关键帧

## 每个关键帧：t 小时；top/hor/gnd 天空顶/地平线/地面色；glow 太阳光晕色和强度 glow_s；
## sun 阳光色、sun_e 阳光强度；amb 环境光；fog/fog_d 距离雾；vol/vol_d 体积雾；expo 曝光；
## lamp 路灯、win 窗户亮灯、star 星星；cl_l/cl_d 云亮部/暗部、cov 云量；moon 月光；sat 饱和度；glow_i 辉光
func _build_keys() -> void:
	var night := {
		"top": "0b1633", "hor": "263a66", "gnd": "0d1119", "glow": "2a3a66", "glow_s": 0.15,
		"sun": "ffb27a", "sun_e": 0.0, "amb": 0.35, "fog": "1d2b4a", "fog_d": 0.003,
		"vol": "3a4d7a", "vol_d": 0.014, "expo": 1.35, "lamp": 1.0, "win": 1.0, "star": 1.0,
		"cl_l": "2e3a5c", "cl_d": "151b30", "cov": 0.35, "moon": 1.0, "sat": 1.0, "glow_i": 0.95,
	}
	_keys = [
		_key(0.0, night),
		_key(4.6, night),
		_key(5.4, {
			"top": "24386e", "hor": "7e7aa6", "gnd": "22232c", "glow": "c48aa0", "glow_s": 0.5,
			"sun": "ffb27a", "sun_e": 0.0, "amb": 0.45, "fog": "6a6a8c", "fog_d": 0.0038,
			"vol": "8a8ab4", "vol_d": 0.02, "expo": 1.2, "lamp": 0.9, "win": 0.7, "star": 0.35,
			"cl_l": "9a8cb0", "cl_d": "4a4a6a", "cov": 0.4, "moon": 0.5, "sat": 1.0, "glow_i": 0.9,
		}),
		_key(6.3, {
			"top": "4c78c2", "hor": "f2bca2", "gnd": "4a4a52", "glow": "ffaa66", "glow_s": 1.3,
			"sun": "ffb27a", "sun_e": 1.3, "amb": 0.7, "fog": "dcbcae", "fog_d": 0.004,
			"vol": "f0d2c4", "vol_d": 0.022, "expo": 1.0, "lamp": 0.0, "win": 0.2, "star": 0.0,
			"cl_l": "ffd9c2", "cl_d": "a48ca4", "cov": 0.42, "moon": 0.0, "sat": 1.06, "glow_i": 0.85,
		}),
		_key(8.0, {
			"top": "5b93de", "hor": "cfe1f2", "gnd": "5a5c60", "glow": "fff0d2", "glow_s": 0.6,
			"sun": "fff0dc", "sun_e": 2.3, "amb": 0.95, "fog": "c9d9ea", "fog_d": 0.0018,
			"vol": "e6eef8", "vol_d": 0.007, "expo": 1.0, "lamp": 0.0, "win": 0.0, "star": 0.0,
			"cl_l": "ffffff", "cl_d": "b9c5d9", "cov": 0.45, "moon": 0.0, "sat": 1.05, "glow_i": 0.7,
		}),
		_key(12.0, {
			"top": "4d8be0", "hor": "c6dbf1", "gnd": "5c5e62", "glow": "fff8ea", "glow_s": 0.4,
			"sun": "fff8f0", "sun_e": 2.6, "amb": 1.0, "fog": "c7d7ea", "fog_d": 0.0016,
			"vol": "eaf0f8", "vol_d": 0.005, "expo": 0.95, "lamp": 0.0, "win": 0.0, "star": 0.0,
			"cl_l": "ffffff", "cl_d": "bfcadb", "cov": 0.5, "moon": 0.0, "sat": 1.04, "glow_i": 0.6,
		}),
		_key(15.3, {
			"top": "5790dc", "hor": "d4e0ec", "gnd": "5c5c5e", "glow": "ffeccc", "glow_s": 0.55,
			"sun": "fff0da", "sun_e": 2.45, "amb": 0.95, "fog": "cdd8e6", "fog_d": 0.0018,
			"vol": "eceef4", "vol_d": 0.006, "expo": 0.97, "lamp": 0.0, "win": 0.0, "star": 0.0,
			"cl_l": "ffffff", "cl_d": "c4c9d6", "cov": 0.48, "moon": 0.0, "sat": 1.05, "glow_i": 0.65,
		}),
		_key(16.9, {
			"top": "6a8ccc", "hor": "f5cc98", "gnd": "5a4c42", "glow": "ffb466", "glow_s": 1.4,
			"sun": "ffc78a", "sun_e": 2.1, "amb": 0.78, "fog": "e9cba6", "fog_d": 0.003,
			"vol": "ffe2c4", "vol_d": 0.013, "expo": 1.0, "lamp": 0.0, "win": 0.15, "star": 0.0,
			"cl_l": "ffd6a8", "cl_d": "a68c94", "cov": 0.45, "moon": 0.0, "sat": 1.1, "glow_i": 0.85,
		}),
		_key(17.8, {
			"top": "4a5c9e", "hor": "ff9e6e", "gnd": "3a3038", "glow": "ff7d45", "glow_s": 1.7,
			"sun": "ff9a5a", "sun_e": 1.25, "amb": 0.58, "fog": "d99484", "fog_d": 0.0036,
			"vol": "ffb496", "vol_d": 0.016, "expo": 1.08, "lamp": 0.55, "win": 0.6, "star": 0.0,
			"cl_l": "ff9f78", "cl_d": "6c5274", "cov": 0.45, "moon": 0.0, "sat": 1.12, "glow_i": 0.95,
		}),
		_key(18.6, {
			"top": "1e3372", "hor": "6a74b4", "gnd": "1a1c28", "glow": "9a7cb4", "glow_s": 0.55,
			"sun": "ff9a5a", "sun_e": 0.0, "amb": 0.45, "fog": "4a5a92", "fog_d": 0.0035,
			"vol": "6a7aba", "vol_d": 0.018, "expo": 1.3, "lamp": 1.0, "win": 1.0, "star": 0.3,
			"cl_l": "4c5486", "cl_d": "2a3052", "cov": 0.4, "moon": 0.4, "sat": 1.05, "glow_i": 1.0,
		}),
		_key(19.6, night),
		_key(24.0, night),
	]


func _key(t: float, src: Dictionary) -> Dictionary:
	var d := {"t": t}
	for k in src:
		var v = src[k]
		if v is String:
			d[k] = Color(v)
		else:
			d[k] = float(v)
	return d


func _sample(t: float) -> Dictionary:
	var n := _keys.size()
	var i := 0
	while i < n - 2 and float(_keys[i + 1]["t"]) <= t:
		i += 1
	var a: Dictionary = _keys[i]
	var b: Dictionary = _keys[i + 1]
	var span := float(b["t"]) - float(a["t"])
	var f := 0.0 if span <= 0.0 else clampf((t - float(a["t"])) / span, 0.0, 1.0)
	f = f * f * (3.0 - 2.0 * f)
	var out := {}
	for key in a:
		var va = a[key]
		var vb = b[key]
		if va is Color:
			out[key] = (va as Color).lerp(vb, f)
		else:
			out[key] = lerpf(va, vb, f)
	return out


# ---------------------------------------------------------------- 应用

func apply() -> void:
	if env == null or sun == null:
		return
	if _keys.is_empty():
		_build_keys()
	var k := _sample(time_of_day)
	var e := sun_elevation(time_of_day)
	var moon: float = k["moon"]
	if e > -3.0:
		_aim(_dir(e, sun_azimuth(time_of_day)))
		sun.light_color = k["sun"]
		sun.light_energy = float(k["sun_e"]) * smoothstep(-3.0, 4.0, e)
		sky_mat.set_shader_parameter("disk_angle", 0.9)
		sky_mat.set_shader_parameter("disk_strength", 28.0 * smoothstep(-3.0, 1.0, e))
		sky_mat.set_shader_parameter("disk_color", k["sun"])
	else:
		_aim(_dir(42.0, -30.0))
		sun.light_color = Color(0.62, 0.72, 1.0)
		sun.light_energy = 0.3 * moon * smoothstep(-3.0, -8.0, e)
		sky_mat.set_shader_parameter("disk_angle", 1.6)
		sky_mat.set_shader_parameter("disk_strength", 5.0 * moon)
		sky_mat.set_shader_parameter("disk_color", Color(0.86, 0.9, 1.0))
	sky_mat.set_shader_parameter("top_color", k["top"])
	sky_mat.set_shader_parameter("horizon_color", k["hor"])
	sky_mat.set_shader_parameter("ground_color", k["gnd"])
	sky_mat.set_shader_parameter("glow_color", k["glow"])
	sky_mat.set_shader_parameter("glow_strength", k["glow_s"])
	sky_mat.set_shader_parameter("star_strength", k["star"])
	sky_mat.set_shader_parameter("cloud_light", k["cl_l"])
	sky_mat.set_shader_parameter("cloud_dark", k["cl_d"])
	sky_mat.set_shader_parameter("cloud_coverage", k["cov"])
	env.ambient_light_energy = k["amb"]
	env.tonemap_exposure = k["expo"]
	# 镜头越高雾越淡（俯瞰、天台镜头不会白茫茫一片）
	var alt := 2.0
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null
	if cam:
		alt = cam.global_position.y
	var fog_scale := clampf(1.25 - alt / 40.0, 0.3, 1.0)
	env.fog_light_color = k["fog"]
	# 深度雾的 density 是最远处的雾量（0~1），由关键帧里的 fog_d 换算
	env.fog_density = clampf(0.36 + float(k["fog_d"]) * 100.0, 0.0, 0.95)
	env.volumetric_fog_albedo = k["vol"]
	# 体积雾只管近处的光柱和灯晕；它算到 90 米为止，再远的东西会被整体蒙上一层，
	# 所以密度压低，远处的空气感交给上面的深度雾
	env.volumetric_fog_density = float(k["vol_d"]) * fog_scale * 0.32
	env.adjustment_saturation = k["sat"]
	env.glow_intensity = k["glow_i"]

	var lamp: float = k["lamp"]
	var win: float = k["win"]
	night_factor = lamp
	for l in lamps:
		if is_instance_valid(l):
			l.light_energy = float(l.get_meta("base_energy", 1.0)) * lamp
			l.visible = lamp > 0.02
	for mat in Mats.night_glow:
		var info: Array = Mats.night_glow[mat]
		var f := lamp if info[0] == "lamp" else win
		(mat as BaseMaterial3D).emission_energy_multiplier = lerpf(info[1], info[2], f)
	for sm in Mats.night_shaders:
		sm.set_shader_parameter("night", win)
	if is_instance_valid(clock_hour):
		clock_hour.rotation.z = -TAU * fmod(time_of_day, 12.0) / 12.0
	if is_instance_valid(clock_minute):
		clock_minute.rotation.z = -TAU * fmod(time_of_day, 1.0)
	time_changed.emit(time_of_day)


## 太阳高度角（度）：6:06 日出，18:06 日落，正午最高 58°
static func sun_elevation(t: float) -> float:
	return 58.0 * sin(PI * (t - 6.1) / 12.0)


## 太阳方位角（度）：0 = 正南，负数偏东，正数偏西
static func sun_azimuth(t: float) -> float:
	return (t - 12.0) / 6.0 * 78.0


static func period_name(t: float) -> String:
	if t < 5.0 or t >= 19.6:
		return "夜晚"
	if t < 6.6:
		return "清晨"
	if t < 10.5:
		return "上午"
	if t < 14.0:
		return "正午"
	if t < 16.6:
		return "下午"
	if t < 18.1:
		return "黄昏"
	return "蓝调时刻"


static func _dir(elev_deg: float, az_deg: float) -> Vector3:
	var e := deg_to_rad(elev_deg)
	var a := deg_to_rad(az_deg)
	return Vector3(-sin(a) * cos(e), sin(e), cos(a) * cos(e)).normalized()


func _aim(to_light: Vector3) -> void:
	var up := Vector3.UP if absf(to_light.y) < 0.98 else Vector3.BACK
	sun.basis = Basis.looking_at(-to_light, up)
