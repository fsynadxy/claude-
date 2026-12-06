@tool
extends AnimatedSprite3D
## 2D 立绘角色（“纸片人”）
##
## 素材在 characters/<角色>/ 里，character.json 记录每组动画的帧、对齐点和步幅：
##   walk_r / walk_l  侧面走路循环（向右 / 向左，各自独立绘制，不靠镜像，所以单侧的头饰永远在正确的一边）
##   turn_r / turn_l  从侧面转到正面（倒着播就是从正面转回侧面）
##   idle             正面待机
## 放在 Player/ModelSlot 下面就能用（占位人偶会自动隐藏），状态机：
##   走路 →（停下）转身面向镜头 → 待机 →（快出发时）转向新方向 → 走路
## 走路播放速度 = 走路速度 ÷ 每帧前进的距离，脚步和移动同步，不会滑步。
## 立绘始终朝向镜头（绕 Y 轴的公告板），接收场景光照、投射影子。

enum State { WALK, TURN_IN, IDLE, TURN_OUT }

@export_dir var character_dir := "res://characters/orange_girl"
## 角色身高（米），决定立绘在场景里的大小
@export var height_m := 1.55
## 转身动画帧率
@export var turn_fps := 9.0

var _meta := {}
var _walker: Node3D
var _state := State.IDLE
var _right := true
var _anim := ""


func _ready() -> void:
	_meta = _load_meta()
	if _meta.is_empty():
		push_warning("找不到角色素材：%s/character.json" % character_dir)
		return
	sprite_frames = _build_frames()
	pixel_size = height_m / float(_meta.get("character_px", 1000))
	billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	shaded = true
	double_sided = true
	alpha_cut = SpriteBase3D.ALPHA_CUT_OPAQUE_PREPASS
	texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	centered = true
	flip_h = false
	_walker = _find_walker()
	_play("idle")
	_state = State.IDLE


func _process(_delta: float) -> void:
	if _meta.is_empty() or _walker == null or Engine.is_editor_hint():
		return
	var moving := bool(_walker.get("moving"))
	var dir_right := _dir_is_right()
	match _state:
		State.WALK:
			if moving:
				_right = dir_right
				var anim := "walk_r" if _right else "walk_l"
				_play(anim)
				var advance_m := float(_meta[anim].get("frame_advance_px", 106.0)) * pixel_size
				speed_scale = float(_walker.get("speed")) / maxf(advance_m, 0.001)
			else:
				_turn(true)
		State.TURN_IN:
			if not is_playing():
				_state = State.IDLE
				_play("idle")
				speed_scale = 1.0
		State.IDLE:
			var left := float(_walker.call("wait_left")) if _walker.has_method("wait_left") else 0.0
			if moving or left <= _turn_time():
				_right = dir_right
				_turn(false)
		State.TURN_OUT:
			if not is_playing():
				_state = State.WALK


## 转身：toward_camera = true 从侧面转到正面；false 从正面转回侧面（同一组帧倒着播）
func _turn(toward_camera: bool) -> void:
	var anim := "turn_r" if _right else "turn_l"
	if not _meta.has(anim):
		# 没有转身帧：直接切换
		if toward_camera:
			_state = State.IDLE
			_play("idle")
			speed_scale = 1.0
		else:
			_state = State.WALK
		return
	_anim = anim
	speed_scale = turn_fps
	if toward_camera:
		play(anim)
		_state = State.TURN_IN
	else:
		play_backwards(anim)
		_state = State.TURN_OUT
	_update_offset()


func _turn_time() -> float:
	var anim := "turn_r" if _right else "turn_l"
	if not _meta.has(anim):
		return 0.0
	return float(_meta[anim]["frames"].size()) / turn_fps


## 移动方向在镜头画面里是不是朝右
func _dir_is_right() -> bool:
	var md: Vector3 = _walker.get("move_dir")
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return md.x >= 0.0
	var d := md.dot(cam.global_basis.x)
	if absf(d) < 0.05:
		return _right
	return d > 0.0


func _load_meta() -> Dictionary:
	var path := character_dir.path_join("character.json")
	if not FileAccess.file_exists(path):
		return {}
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}


func _build_frames() -> SpriteFrames:
	var sf := SpriteFrames.new()
	sf.remove_animation("default")
	for anim in ["walk_r", "walk_l", "turn_r", "turn_l", "idle"]:
		if not _meta.has(anim):
			continue
		sf.add_animation(anim)
		sf.set_animation_loop(anim, not anim.begins_with("turn"))
		sf.set_animation_speed(anim, 1.0)
		for fn in _meta[anim]["frames"]:
			var tex := load(character_dir.path_join(fn)) as Texture2D
			if tex:
				sf.add_frame(anim, tex)
	return sf


func _play(anim: String) -> void:
	if anim == _anim and is_playing():
		return
	if not _meta.has(anim):
		anim = "walk_r" if _meta.has("walk_r") else "idle"
	_anim = anim
	play(anim)
	_update_offset()


## 让每组动画的对齐点（侧面帧是头顶、正面帧是两脚中间）落在节点原点，脚底踩在地面
func _update_offset() -> void:
	var info: Dictionary = _meta.get(_anim, {})
	if info.is_empty():
		return
	offset = Vector2(float(info["width_px"]) * 0.5 - float(info["anchor_x_px"]), 0.0)
	var tex := sprite_frames.get_frame_texture(_anim, 0)
	if tex:
		position.y = (tex.get_height() * 0.5 - float(_meta.get("bottom_pad_px", 0))) * pixel_size


func _find_walker() -> Node3D:
	var n := get_parent()
	while n:
		if n.get("move_dir") != null:
			return n as Node3D
		n = n.get_parent()
	return null
