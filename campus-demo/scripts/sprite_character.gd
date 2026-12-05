@tool
extends AnimatedSprite3D
## 2D 立绘角色（“纸片人”）
##
## 素材在 characters/<角色>/ 里：侧面走路 8 帧 + 正面待机 1 帧，character.json 记录尺寸和对齐点。
## 放在 Walker/ModelSlot 下面就能用（占位人偶会自动隐藏）：
##   · 走路时播放 walk，并根据移动方向在镜头里是向左还是向右自动镜像
##   · 停下时转成正面待机
##   · 播放速度 = 走路速度 ÷ 每帧前进的距离，脚步和移动同步，不会“滑步”
## 立绘始终朝向镜头（绕 Y 轴的公告板），会接收场景光照、投射影子。

@export_dir var character_dir := "res://characters/orange_girl"
## 角色身高（米），决定立绘在场景里的大小
@export var height_m := 1.55

var _meta := {}
var _walker: Node3D
var _flipped := false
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
	_walker = _find_walker()
	_set_anim("idle")


func _process(_delta: float) -> void:
	if _meta.is_empty() or _walker == null:
		return
	var moving: bool = bool(_walker.get("moving")) and not Engine.is_editor_hint()
	if moving:
		_set_anim("walk")
		var cam := get_viewport().get_camera_3d()
		var md: Vector3 = _walker.get("move_dir")
		if cam:
			var d := md.dot(cam.global_basis.x)
			if absf(d) > 0.05:
				_set_flip(d < 0.0)
		var advance_m := float(_meta["walk"]["frame_advance_px"]) * pixel_size
		speed_scale = float(_walker.get("speed")) / maxf(advance_m, 0.001)
	else:
		_set_anim("idle")
		speed_scale = 1.0


func _load_meta() -> Dictionary:
	var path := character_dir.path_join("character.json")
	if not FileAccess.file_exists(path):
		return {}
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}


func _build_frames() -> SpriteFrames:
	var sf := SpriteFrames.new()
	sf.remove_animation("default")
	for anim in ["walk", "idle"]:
		sf.add_animation(anim)
		sf.set_animation_loop(anim, true)
		sf.set_animation_speed(anim, 1.0)
		for fn in _meta[anim]["frames"]:
			var tex := load(character_dir.path_join(fn)) as Texture2D
			if tex:
				sf.add_frame(anim, tex)
	return sf


func _set_anim(anim: String) -> void:
	if anim == _anim:
		return
	_anim = anim
	play(anim)
	flip_h = _flipped and anim == "walk"
	_update_offset()


func _set_flip(on: bool) -> void:
	if on == _flipped:
		return
	_flipped = on
	flip_h = on and _anim == "walk"
	_update_offset()


## 让对齐点（走路帧是头顶，正面帧是两脚中间）正好落在节点原点上，脚底踩在地面
func _update_offset() -> void:
	var info: Dictionary = _meta.get(_anim, {})
	if info.is_empty():
		return
	var w := float(info["width_px"])
	var ax := float(info["anchor_x_px"])
	var dx := w * 0.5 - ax
	offset = Vector2(-dx if _flipped and _anim == "walk" else dx, 0.0)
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
