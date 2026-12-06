extends CanvasLayer
## 画面 UI：电影黑边、暗角、时间显示、操作说明、提示文字、转场淡入

const Mats := preload("res://scripts/mats.gd")

const HELP := "鼠标 看四周   WASD / 方向键 走路   Shift 跑   V 上帝视角 ↔ 第一人称   Tab 切换镜头（第一人称 / 上帝视角 / 巡游 / 自由飞行）   R 自动散步   Esc 释放鼠标\n1–6 时间：清晨 · 上午 · 正午 · 黄昏 · 蓝调 · 夜晚   [ ] 时间快慢   空格 暂停时间   T 移轴景深   L 电影黑边   P 樱花飘落   G SDFGI   F11 全屏   F1 隐藏说明"

var day_night: Node
var director: Node
var _top: ColorRect
var _bottom: ColorRect
var _fade: ColorRect
var _help: Label
var _clock: Label
var _toast: Label
var _hint: Label
var _toast_t := 0.0
var _minimal := false


func _ready() -> void:
	layer = 5
	var font := Mats.cjk_font()
	var vignette := ColorRect.new()
	vignette.set_anchors_preset(Control.PRESET_FULL_RECT)
	vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var vm := ShaderMaterial.new()
	vm.shader = preload("res://shaders/vignette.gdshader")
	vignette.material = vm
	add_child(vignette)
	_top = _bar(0.0, 0.095)
	_bottom = _bar(0.905, 1.0)
	_clock = _label(font, 22, HORIZONTAL_ALIGNMENT_RIGHT, 0.0, 0.095)
	_help = _label(font, 14, HORIZONTAL_ALIGNMENT_LEFT, 0.905, 1.0)
	_help.text = HELP
	_help.label_settings.font_color = Color(1, 1, 1, 0.62)
	_toast = _label(font, 26, HORIZONTAL_ALIGNMENT_CENTER, 0.1, 0.2)
	_toast.modulate.a = 0.0
	_hint = _label(font, 16, HORIZONTAL_ALIGNMENT_CENTER, 0.85, 0.9)
	_hint.label_settings.font_color = Color(1, 1, 1, 0.75)
	_fade = ColorRect.new()
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade.color = Color(0, 0, 0, 0)
	add_child(_fade)


func _process(delta: float) -> void:
	if day_night:
		var t: float = day_night.time_of_day
		var h := int(t)
		var m := int((t - h) * 60.0)
		_clock.text = "%02d:%02d   %s" % [h, m, day_night.period_name(t)]
	if director and director.has_method("hint_text"):
		_hint.text = "" if _minimal else director.hint_text()
	_toast_t -= delta
	_toast.modulate.a = clampf(_toast_t, 0.0, 1.0)
	if _fade.color.a > 0.0:
		_fade.color.a = maxf(0.0, _fade.color.a - delta * 1.8)


func toast(text: String) -> void:
	if _minimal:
		return
	_toast.text = text
	_toast_t = 2.5


## 转场：瞬间黑一下再淡入
func flash() -> void:
	if not _minimal:
		_fade.color.a = 1.0


func toggle_letterbox() -> void:
	_top.visible = not _top.visible
	_bottom.visible = _top.visible


func toggle_help() -> void:
	_help.visible = not _help.visible


## 只留黑边和暗角（截图 / 录屏用）
func set_minimal(on: bool) -> void:
	_minimal = on
	_help.visible = not on
	_clock.visible = not on
	_toast.visible = not on
	_hint.visible = not on


func _bar(top: float, bottom: float) -> ColorRect:
	var r := ColorRect.new()
	r.color = Color.BLACK
	r.anchor_left = 0.0
	r.anchor_right = 1.0
	r.anchor_top = top
	r.anchor_bottom = bottom
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(r)
	return r


func _label(font: Font, size: int, align: HorizontalAlignment, a_top: float, a_bottom: float) -> Label:
	var l := Label.new()
	var ls := LabelSettings.new()
	ls.font = font
	ls.font_size = size
	ls.font_color = Color(1, 1, 1, 0.88)
	ls.shadow_size = 3
	ls.shadow_color = Color(0, 0, 0, 0.45)
	ls.shadow_offset = Vector2(1, 1)
	l.label_settings = ls
	l.horizontal_alignment = align
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.anchor_left = 0.0
	l.anchor_right = 1.0
	l.anchor_top = a_top
	l.anchor_bottom = a_bottom
	l.offset_left = 48.0
	l.offset_right = -48.0
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(l)
	return l
