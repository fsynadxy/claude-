extends Node3D
## A glowing "orange lantern flower" (the heroine's hair ornament) waiting to
## be picked up. Bobs, flips like a coin and lights the ground around it.

var id := 0
var taken := false
var _t := 0.0
var _sprite: Sprite3D
var _light: OmniLight3D
var _sparkles: GPUParticles3D


func _ready() -> void:
	_t = randf() * 10.0
	_sprite = Sprite3D.new()
	_sprite.texture = load("res://assets/sprites/flower.png")
	_sprite.pixel_size = 0.026
	_sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	_sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_sprite.shaded = false
	_sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	_sprite.modulate = Color(1.7, 1.35, 1.1)       # HDR -> picks up bloom
	_sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_sprite.position.y = 0.75
	add_child(_sprite)
	_light = OmniLight3D.new()
	_light.light_color = Color(1.0, 0.62, 0.32)
	_light.light_energy = 1.6
	_light.omni_range = 2.6
	_light.position.y = 0.7
	add_child(_light)
	_sparkles = FX.sparkles(7, 0.4)
	_sparkles.position.y = 0.75
	add_child(_sparkles)


func _process(delta: float) -> void:
	if taken:
		return
	_t += delta
	_sprite.position.y = 0.75 + sin(_t * 2.2) * 0.08
	_sprite.scale.x = cos(_t * 1.7)
	_light.light_energy = 1.4 + sin(_t * 3.1) * 0.25


func take() -> void:
	if taken:
		return
	taken = true
	_sparkles.emitting = false
	_sprite.scale.x = 1.0
	var tw := create_tween().set_parallel(true)
	tw.tween_property(_sprite, "position:y", 2.1, 0.6).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(_sprite, "scale", Vector3(1.6, 1.6, 1.6), 0.6)
	tw.tween_property(_sprite, "modulate:a", 0.0, 0.6).set_delay(0.25)
	tw.tween_property(_light, "light_energy", 0.0, 0.6)
	tw.chain().tween_callback(queue_free)
