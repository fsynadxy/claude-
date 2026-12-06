extends Node3D
## 入口：把各模块连起来，处理键盘操作和命令行参数。
##
## 命令行参数（写在 -- 之后，截图 / 录屏时用）：
##   --time=17.2        初始时间（小时）
##   --speed=0          时间流速（小时/秒），0 = 定格
##   --cam=follow|track|tour|free
##   --shot=3           巡游镜头定格在第 3 个机位（配合 --progress=0.5）
##   --walk=150         角色瞬移到散步路线 150 米处，并开始自动散步
##   --auto             自动散步
##   --still            停止自动散步（站着不动）
##   --pos=x,z[,yaw]    角色瞬移到任意位置（yaw 为朝向，角度制，0 = 朝南）
##   --follow=yaw,pitch,dist  第三人称镜头摆位（角度制，yaw 0 = 从南往北看）
##   --free=x,y,z,yaw,pitch   自由镜头摆位（角度制）
##   --press=w,shift    一直按住这些键（录屏 / 测试操控用）
##   --keys=a@0-3,w@3-6 按时间段按住按键（秒），录一段自由走动的演示用
##   --trace            每秒在控制台打印角色位置
##   --traffic=50       车流和电车的时间往后拨 50 秒（截图时让电车正好开到画面里）
##   --nohud            只保留黑边和暗角
##   --nopetals         关掉樱花飘落

const Mats := preload("res://scripts/mats.gd")

@onready var campus: Node3D = $Campus
@onready var day_night: Node = $DayNight
@onready var player: CharacterBody3D = $Player
@onready var director: Node3D = $CameraDirector
@onready var hud: CanvasLayer = $HUD
@onready var effects: Node3D = $Effects

const START := Vector3(-32.0, 0.1, 0.8)

var _pending_pos := PackedFloat64Array()
## --keys 的按键时间表：[键码, 开始, 结束, 当前是否按下]
var _key_plan: Array = []
var _clock := 0.0
const PRESETS := [6.25, 8.6, 12.0, 16.9, 18.5, 21.5]
const PRESET_NAMES := ["清晨", "上午", "正午", "黄昏", "蓝调时刻", "夜晚"]


func _ready() -> void:
	day_night.lamps = campus.lamp_lights
	day_night.clock_hour = campus.clock_hour
	day_night.clock_minute = campus.clock_minute
	player.set_route(campus.route)
	player.teleport(START, Vector3.RIGHT)
	player.director = director
	player.control_changed.connect(hud.toast)
	director.player = player
	director.shots = campus.shots
	director.hud = hud
	director.mode_changed.connect(hud.toast)
	effects.camera = director.camera
	effects.day_night = day_night
	hud.day_night = day_night
	_apply_cmdline()
	day_night.apply()
	# 瞬移要等碰撞体进了物理世界才能测地面高度
	if _pending_pos.size() >= 2:
		await get_tree().physics_frame
		await get_tree().physics_frame
		var yaw := deg_to_rad(_pending_pos[2]) if _pending_pos.size() >= 3 else PI * 0.5
		var p := Vector3(_pending_pos[0], 0.0, _pending_pos[1])
		player.teleport(Vector3(p.x, _ground_height(p), p.z), Vector3(sin(yaw), 0.0, cos(yaw)))
		director.snap()


func _apply_cmdline() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		var key := kv[0]
		var val := kv[1] if kv.size() > 1 else ""
		match key:
			"time":
				day_night.time_of_day = val.to_float()
			"speed":
				day_night.hours_per_second = val.to_float()
			"cam":
				director.set_mode(maxi(0, director.MODE_KEYS.find(val)))
			"shot":
				director.shot_index = val.to_int()
				director.set_mode(director.Mode.TOUR)
				director.hold_shot_progress = 0.5
			"progress":
				director.hold_shot_progress = val.to_float()
			"walk":
				player.jump_to(val.to_float())
				player.set_control(player.Drive.AUTO)
			"auto":
				player.set_control(player.Drive.AUTO)
			"still":
				player.set_control(player.Drive.MANUAL)
			"pos":
				_pending_pos = val.split_floats(",")
			"follow":
				var f := val.split_floats(",")
				if f.size() >= 3:
					director.place_follow(f[0], f[1], f[2])
			"free":
				var f := val.split_floats(",")
				if f.size() >= 5:
					director.place_free(Vector3(f[0], f[1], f[2]), f[3], f[4])
			"press":
				for kn in val.split(","):
					var ev := InputEventKey.new()
					ev.physical_keycode = OS.find_keycode_from_string(kn.strip_edges())
					ev.keycode = ev.physical_keycode
					ev.pressed = true
					Input.parse_input_event(ev)
			"keys":
				for item in val.split(","):
					var parts := item.split("@")
					if parts.size() == 2:
						var span := parts[1].split_floats("-")
						_key_plan.append([OS.find_keycode_from_string(parts[0].strip_edges()), span[0], span[1], false])
			"trace":
				var t := Timer.new()
				t.wait_time = 1.0
				t.autostart = true
				t.timeout.connect(func(): print("player ", player.global_position, " speed ", snappedf(player.speed, 0.01)))
				add_child(t)
			"nossr":
				day_night.env.ssr_enabled = false
			"traffic":
				for sm in Mats.night_shaders:
					sm.set_shader_parameter("time_shift", val.to_float())
			"nohud":
				hud.set_minimal(true)
			"nopetals":
				effects.set_petals(false)


func _process(delta: float) -> void:
	if _key_plan.is_empty():
		return
	_clock += delta
	for k in _key_plan:
		var want: bool = _clock >= float(k[1]) and _clock < float(k[2])
		if want != bool(k[3]):
			k[3] = want
			var ev := InputEventKey.new()
			ev.physical_keycode = int(k[0])
			ev.keycode = int(k[0])
			ev.pressed = want
			Input.parse_input_event(ev)


func _unhandled_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k == null or not k.pressed or k.echo:
		return
	match k.keycode:
		KEY_TAB:
			director.next_mode()
		KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6:
			var i: int = k.keycode - KEY_1
			day_night.time_of_day = PRESETS[i]
			hud.toast("时间 → %s" % PRESET_NAMES[i])
		KEY_BRACKETLEFT:
			day_night.hours_per_second = maxf(day_night.hours_per_second * 0.5, 0.004)
			hud.toast("时间流速 ×%.2f" % (day_night.hours_per_second / 0.05))
		KEY_BRACKETRIGHT:
			day_night.hours_per_second = minf(day_night.hours_per_second * 2.0, 3.2)
			hud.toast("时间流速 ×%.2f" % (day_night.hours_per_second / 0.05))
		KEY_SPACE:
			day_night.paused = not day_night.paused
			hud.toast("时间暂停" if day_night.paused else "时间继续")
		KEY_H:
			player.visible = not player.visible
		KEY_R:
			player.toggle_control()
		KEY_L:
			hud.toggle_letterbox()
		KEY_P:
			effects.toggle_petals()
		KEY_G:
			day_night.use_sdfgi = not day_night.use_sdfgi
			hud.toast("SDFGI 全局光照：" + ("开" if day_night.use_sdfgi else "关"))
		KEY_F1:
			hud.toggle_help()
		KEY_F11:
			var w := get_window()
			w.mode = Window.MODE_WINDOWED if w.mode == Window.MODE_FULLSCREEN else Window.MODE_FULLSCREEN


## 从高处往下打射线找地面高度（瞬移时用，避免卡进台阶里）
func _ground_height(p: Vector3) -> float:
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 60, 0), p + Vector3(0, -5, 0))
	q.exclude = [player.get_rid()]
	var hit := space.intersect_ray(q)
	return float(hit["position"].y) + 0.02 if not hit.is_empty() else 0.1
