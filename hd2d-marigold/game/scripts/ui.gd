extends CanvasLayer
## All 2D UI, built in code: title screen, HUD, dialogue box with portrait,
## interaction prompt, toasts, ending card, vignette and fades.
## Base resolution is 1920x1080 (canvas_items stretch); font sizes are
## multiples of 36 so the 12px pixel font stays crisp at 720p and 1080p.

signal start_pressed
signal _advance

const GOLD := Color(0.98, 0.78, 0.52)
const INK := Color(0.10, 0.06, 0.06, 0.9)
const CHARS_PER_SEC := 34.0

var auto_advance := false        # demo / screenshot driver
var font: FontFile

var root: Control
var _title: Control
var _title_art: TextureRect
var _press: Label
var _hud: Control
var _flower_label: Label
var _dlg: Control
var _name_panel: PanelContainer
var _name_label: Label
var _portrait_box: Control
var _text: RichTextLabel
var _next: Label
var _toast: PanelContainer
var _toast_label: Label
var _prompt: PanelContainer
var _prompt_label: Label
var _help: Label
var _ending: Control
var _fade: ColorRect
var _typing := false
var _t := 0.0


func _ready() -> void:
	layer = 5
	font = load("res://assets/fonts/fusion-pixel-12px-proportional-sc.woff2")
	font.antialiasing = TextServer.FONT_ANTIALIASING_NONE
	font.hinting = TextServer.HINTING_NONE
	font.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_DISABLED
	var th := Theme.new()
	th.default_font = font
	th.default_font_size = 36
	th.set_color("font_color", "Label", Color(0.99, 0.95, 0.88))
	th.set_color("default_color", "RichTextLabel", Color(0.99, 0.95, 0.88))

	var vig_layer := CanvasLayer.new()
	vig_layer.layer = 1
	add_child(vig_layer)
	var vig := ColorRect.new()
	vig.set_anchors_preset(Control.PRESET_FULL_RECT)
	vig.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var vm := ShaderMaterial.new()
	vm.shader = load("res://shaders/vignette.gdshader")
	vig.material = vm
	vig_layer.add_child(vig)

	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = th
	add_child(root)
	_build_hud()
	_build_prompt()
	_build_toast()
	_build_dialogue()
	_build_help()
	_build_title()
	_build_ending()
	_fade = ColorRect.new()
	_fade.color = Color(0.05, 0.03, 0.03, 1.0)
	_fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_fade)


# ------------------------------------------------------------------ helpers
func _box(bg: Color, border: Color, bw := 3, radius := 8, margin := 18) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = margin
	sb.content_margin_right = margin
	sb.content_margin_top = margin * 0.6
	sb.content_margin_bottom = margin * 0.6
	sb.shadow_color = Color(0, 0, 0, 0.35)
	sb.shadow_size = 6
	sb.shadow_offset = Vector2(0, 4)
	return sb


func _label(text: String, size := 36, color := Color(0.99, 0.95, 0.88), outline := 0) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	if outline > 0:
		l.add_theme_constant_override("outline_size", outline)
		l.add_theme_color_override("font_outline_color", Color(0.22, 0.09, 0.05))
	return l


# ------------------------------------------------------------------ HUD
func _build_hud() -> void:
	_hud = Control.new()
	_hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud.visible = false
	root.add_child(_hud)
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _box(INK, GOLD, 3, 40, 22))
	panel.position = Vector2(40, 36)
	_hud.add_child(panel)
	var hb := HBoxContainer.new()
	hb.add_theme_constant_override("separation", 14)
	panel.add_child(hb)
	var icon := TextureRect.new()
	icon.texture = load("res://assets/ui/flower_icon.png")
	icon.custom_minimum_size = Vector2(72, 72)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	hb.add_child(icon)
	_flower_label = _label("0 / 8", 72, GOLD, 8)
	hb.add_child(_flower_label)


func set_flowers(n: int, total: int, pulse := true) -> void:
	_flower_label.text = "%d / %d" % [n, total]
	if pulse:
		_flower_label.pivot_offset = _flower_label.size / 2
		var tw := create_tween()
		tw.tween_property(_flower_label, "scale", Vector2(1.35, 1.35), 0.12)
		tw.tween_property(_flower_label, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK)


func show_hud(on: bool) -> void:
	_hud.visible = on
	_help.visible = on


# ------------------------------------------------------------------ prompt / toast / help
func _build_prompt() -> void:
	_prompt = PanelContainer.new()
	_prompt.add_theme_stylebox_override("panel", _box(INK, GOLD, 3, 30, 16))
	_prompt_label = _label("E 调查", 36, GOLD)
	_prompt.add_child(_prompt_label)
	_prompt.visible = false
	root.add_child(_prompt)


func show_prompt(screen_pos: Vector2, text := "调查") -> void:
	_prompt_label.text = "▶ " + text
	_prompt.visible = true
	_prompt.reset_size()
	var bob := sin(_t * 5.0) * 4.0
	_prompt.position = (screen_pos - Vector2(_prompt.size.x / 2, _prompt.size.y + bob)).round()


func hide_prompt() -> void:
	_prompt.visible = false


func _build_toast() -> void:
	_toast = PanelContainer.new()
	_toast.add_theme_stylebox_override("panel", _box(INK, GOLD, 3, 12, 26))
	_toast_label = _label("", 36, Color(1, 0.93, 0.8))
	_toast.add_child(_toast_label)
	_toast.modulate.a = 0.0
	root.add_child(_toast)


func toast(text: String, hold := 2.2) -> void:
	_toast_label.text = text
	_toast.reset_size()
	var vp := root.get_viewport_rect().size
	_toast.position = Vector2((vp.x - _toast.size.x) / 2, 150)
	var tw := create_tween()
	tw.tween_property(_toast, "modulate:a", 1.0, 0.25)
	tw.tween_interval(hold)
	tw.tween_property(_toast, "modulate:a", 0.0, 0.5)


func _build_help() -> void:
	_help = _label("WASD/方向键 移动 · Shift 奔跑 · E/空格 调查 · H 隐藏", 36, Color(1, 0.95, 0.85, 0.85), 6)
	_help.visible = false
	root.add_child(_help)
	_help.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 36)


# ------------------------------------------------------------------ dialogue
func _build_dialogue() -> void:
	_dlg = Control.new()
	_dlg.set_anchors_preset(Control.PRESET_FULL_RECT)
	_dlg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dlg.visible = false
	root.add_child(_dlg)

	var panel := Panel.new()
	panel.add_theme_stylebox_override("panel", _box(Color(0.09, 0.06, 0.06, 0.9), GOLD, 4, 14, 0))
	panel.anchor_left = 0.0
	panel.anchor_right = 1.0
	panel.anchor_top = 1.0
	panel.anchor_bottom = 1.0
	panel.offset_left = 200
	panel.offset_right = -200
	panel.offset_top = -330
	panel.offset_bottom = -48
	_dlg.add_child(panel)
	# inner hairline, a little ornate touch
	var inner := Panel.new()
	var ib := StyleBoxFlat.new()
	ib.bg_color = Color(0, 0, 0, 0)
	ib.border_color = Color(GOLD, 0.35)
	ib.set_border_width_all(2)
	ib.set_corner_radius_all(8)
	inner.add_theme_stylebox_override("panel", ib)
	inner.set_anchors_preset(Control.PRESET_FULL_RECT)
	inner.offset_left = 12
	inner.offset_top = 12
	inner.offset_right = -12
	inner.offset_bottom = -12
	inner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(inner)

	_portrait_box = Control.new()
	_portrait_box.position = Vector2(26, -96)
	_portrait_box.size = Vector2(300, 352)
	panel.add_child(_portrait_box)
	var frame := Panel.new()
	frame.add_theme_stylebox_override("panel", _box(Color(0.98, 0.9, 0.78, 1), GOLD, 4, 14, 0))
	frame.size = Vector2(300, 352)
	_portrait_box.add_child(frame)
	var por := TextureRect.new()
	por.texture = load("res://assets/ui/portrait.png")
	por.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	por.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	por.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	por.position = Vector2(8, 8)
	por.size = Vector2(284, 336)
	_portrait_box.add_child(por)

	_name_panel = PanelContainer.new()
	_name_panel.add_theme_stylebox_override("panel", _box(Color(0.80, 0.36, 0.18, 1), GOLD, 3, 10, 22))
	_name_panel.position = Vector2(360, -34)
	_name_label = _label("", 36, Color(1, 0.96, 0.9))
	_name_panel.add_child(_name_label)
	panel.add_child(_name_panel)

	_text = RichTextLabel.new()
	_text.bbcode_enabled = true
	_text.scroll_active = false
	_text.add_theme_font_size_override("normal_font_size", 36)
	_text.add_theme_constant_override("line_separation", 14)
	_text.set_anchors_preset(Control.PRESET_FULL_RECT)
	_text.offset_left = 360
	_text.offset_top = 44
	_text.offset_right = -56
	_text.offset_bottom = -30
	_text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(_text)

	_next = _label("▼", 36, GOLD)
	_next.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_next.position = Vector2(-70, -66)
	panel.add_child(_next)


## lines: Array of {speaker: String, portrait: bool, text: String}
func dialogue(lines: Array) -> void:
	_dlg.visible = true
	_dlg.modulate.a = 0.0
	create_tween().tween_property(_dlg, "modulate:a", 1.0, 0.2)
	for line in lines:
		var speaker: String = line.get("speaker", "")
		var has_portrait: bool = line.get("portrait", false)
		_name_panel.visible = speaker != ""
		_name_label.text = speaker
		_portrait_box.visible = has_portrait
		_text.offset_left = 360 if has_portrait else 64
		_name_panel.position.x = 360 if has_portrait else 64
		_text.text = line["text"]
		_text.visible_characters = 0
		_next.visible = false
		_typing = true
		var total := _text.get_total_character_count()
		var shown := 0.0
		while _typing and _text.visible_characters < total:
			await get_tree().process_frame
			shown += get_process_delta_time() * CHARS_PER_SEC
			var n := mini(int(shown), total)
			if n != _text.visible_characters:
				if n % 2 == 0:
					Game.sfx("blip", -20.0, randf_range(0.95, 1.08))
				_text.visible_characters = n
		_text.visible_characters = -1
		_typing = false
		_next.visible = true
		if auto_advance:
			get_tree().create_timer(1.3).timeout.connect(func(): _advance.emit(), CONNECT_ONE_SHOT)
		await _advance
		Game.sfx("confirm", -18.0)
	var tw := create_tween()
	tw.tween_property(_dlg, "modulate:a", 0.0, 0.15)
	await tw.finished
	_dlg.visible = false


func is_dialogue_open() -> bool:
	return _dlg.visible


# ------------------------------------------------------------------ title
func _build_title() -> void:
	_title = Control.new()
	_title.set_anchors_preset(Control.PRESET_FULL_RECT)
	_title.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title.visible = false
	root.add_child(_title)
	var grad := Gradient.new()
	grad.set_color(0, Color(0.08, 0.04, 0.04, 0.82))
	grad.set_color(1, Color(0.08, 0.04, 0.04, 0.0))
	var gt := GradientTexture2D.new()
	gt.gradient = grad
	gt.width = 512
	gt.height = 8
	gt.fill_from = Vector2(0.15, 0)
	gt.fill_to = Vector2(0.72, 0)
	var shade := TextureRect.new()
	shade.texture = gt
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	shade.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_title.add_child(shade)

	_title_art = TextureRect.new()
	_title_art.texture = load("res://assets/ui/title_art.png")
	_title_art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_title_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_title_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	_title_art.anchor_left = 1.0
	_title_art.anchor_right = 1.0
	_title_art.offset_left = -700
	_title_art.offset_right = -110
	_title_art.offset_top = 70
	_title_art.offset_bottom = 1080
	_title.add_child(_title_art)

	var vb := VBoxContainer.new()
	vb.position = Vector2(150, 250)
	vb.add_theme_constant_override("separation", 18)
	_title.add_child(vb)
	vb.add_child(_label("～ 秋灯祭之夜 ～", 36, Color(1, 0.85, 0.7), 6))
	vb.add_child(_label("橘花小镇", 144, Color(1.0, 0.84, 0.6), 14))
	vb.add_child(_label("Marigold Town", 72, Color(0.98, 0.66, 0.44), 10))
	var sp := Control.new()
	sp.custom_minimum_size = Vector2(0, 150)
	vb.add_child(sp)
	_press = _label("— 按 Enter / 空格 开始 —", 36, Color(1, 0.95, 0.85), 6)
	vb.add_child(_press)
	var cr := _label("Godot 4.7 · Blender 4.5 · HD-2D demo", 36, Color(1, 0.9, 0.8, 0.55), 4)
	cr.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	cr.position = Vector2(150, -90)
	_title.add_child(cr)


func show_title(on: bool) -> void:
	if on:
		_title.visible = true
		_title.modulate.a = 1.0
	else:
		var tw := create_tween()
		tw.tween_property(_title, "modulate:a", 0.0, 0.8)
		tw.tween_callback(func(): _title.visible = false)


# ------------------------------------------------------------------ ending
func _build_ending() -> void:
	_ending = Control.new()
	_ending.set_anchors_preset(Control.PRESET_FULL_RECT)
	_ending.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ending.visible = false
	root.add_child(_ending)
	var bg := ColorRect.new()
	bg.color = Color(0.05, 0.03, 0.05, 0.45)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	_ending.add_child(bg)
	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 24)
	vb.set_anchors_preset(Control.PRESET_FULL_RECT)
	_ending.add_child(vb)
	for l in [_label("～ 完 ～", 108, Color(1, 0.86, 0.62), 12),
			_label("橘灯花全部归来，古树重新点亮了秋灯祭。", 36, Color(1, 0.95, 0.88), 6),
			_label("感谢游玩", 72, Color(0.98, 0.7, 0.48), 10),
			_label("（之后可以继续在夜晚的小镇里散步）", 36, Color(1, 0.92, 0.84, 0.8), 6)]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		vb.add_child(l)


func show_ending(on: bool) -> void:
	if on:
		_ending.visible = true
		_ending.modulate.a = 0.0
		create_tween().tween_property(_ending, "modulate:a", 1.0, 1.2)
	else:
		var tw := create_tween()
		tw.tween_property(_ending, "modulate:a", 0.0, 1.0)
		tw.tween_callback(func(): _ending.visible = false)


# ------------------------------------------------------------------ fades / input
func fade(to_alpha: float, time := 0.8) -> void:
	var tw := create_tween()
	tw.tween_property(_fade, "color:a", to_alpha, time)
	await tw.finished


func _process(delta: float) -> void:
	_t += delta
	if _title.visible:
		_press.modulate.a = 0.55 + 0.45 * sin(_t * 3.0)
		_title_art.position.y = 70 + sin(_t * 1.3) * 8.0
	if _next.visible:
		_next.position.y = -66 + (6 if sin(_t * 6.0) > 0.0 else 0)


func _input(event: InputEvent) -> void:
	if _title.visible and _title.modulate.a > 0.99 and event.is_pressed() and not event.is_echo():
		if event is InputEventKey or event is InputEventJoypadButton or event is InputEventMouseButton:
			start_pressed.emit()
			get_viewport().set_input_as_handled()
			return
	if _dlg.visible and event.is_action_pressed(&"interact"):
		if _typing:
			_typing = false
		else:
			_advance.emit()
		get_viewport().set_input_as_handled()
	if event.is_action_pressed(&"toggle_help") and _hud.visible:
		_help.visible = not _help.visible
