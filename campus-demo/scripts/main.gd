extends Node3D
## 入口：把各模块连起来，处理键盘操作和命令行参数。
##
## 命令行参数（写在 -- 之后，截图 / 录屏时用）：
##   --time=17.2        初始时间（小时）
##   --speed=0          时间流速（小时/秒），0 = 定格
##   --cam=track|tour|free
##   --shot=3           巡游镜头定格在第 3 个机位（配合 --progress=0.5）
##   --walk=150         人偶直接站到路线 150 米处
##   --still            人偶原地不动
##   --free=x,y,z,yaw,pitch   自由镜头摆位（角度制）
##   --nohud            只保留黑边和暗角
##   --nopetals         关掉樱花飘落

@onready var campus: Node3D = $Campus
@onready var day_night: Node = $DayNight
@onready var walker: Node3D = $Walker
@onready var director: Node3D = $CameraDirector
@onready var hud: CanvasLayer = $HUD
@onready var effects: Node3D = $Effects

const PRESETS := [6.25, 8.6, 12.0, 16.9, 18.5, 21.5]
const PRESET_NAMES := ["清晨", "上午", "正午", "黄昏", "蓝调时刻", "夜晚"]


func _ready() -> void:
	day_night.lamps = campus.lamp_lights
	day_night.clock_hour = campus.clock_hour
	day_night.clock_minute = campus.clock_minute
	walker.set_route(campus.route)
	walker.jump_to(60.0)
	director.walker = walker
	director.shots = campus.shots
	director.hud = hud
	director.mode_changed.connect(hud.toast)
	effects.camera = director.camera
	effects.day_night = day_night
	hud.day_night = day_night
	_apply_cmdline()
	day_night.apply()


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
				director.set_mode(maxi(0, ["track", "tour", "free"].find(val)))
			"shot":
				director.set_mode(1)
				director.shot_index = val.to_int()
				director.hold_shot_progress = 0.5
			"progress":
				director.hold_shot_progress = val.to_float()
			"walk":
				walker.jump_to(val.to_float())
			"still":
				walker.speed = 0.0
			"free":
				var f := val.split_floats(",")
				if f.size() >= 5:
					director.place_free(Vector3(f[0], f[1], f[2]), f[3], f[4])
			"nohud":
				hud.set_minimal(true)
			"nopetals":
				effects.set_petals(false)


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
			walker.visible = not walker.visible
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
