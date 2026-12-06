extends CharacterBody3D
## The heroine: a pixel sprite walking on the 3D diorama (HD-2D).
## Movement is camera-relative on the XZ plane; the sprite only has
## left/right walk cycles, so moving straight up/down keeps the last facing.

const WALK_SPEED := 3.4
const RUN_SPEED := 5.8
const ACCEL := 12.0
const GRAVITY := 24.0
const WALK_FPS := 10.0

@onready var sprite: AnimatedSprite3D = $Sprite

var facing := 1                    # 1 = right, -1 = left
var input_enabled := false
var auto_move := Vector2.ZERO      # driven by cutscenes / the demo autopilot
var auto_run := false
var _last_frame := -1
var _t := 0.0
var _floor_name := ""


func _physics_process(delta: float) -> void:
	_t += delta
	var dir := Vector2.ZERO
	var running := false
	if input_enabled:
		dir = Input.get_vector(&"move_left", &"move_right", &"move_up", &"move_down")
		running = Input.is_action_pressed(&"run")
	if auto_move != Vector2.ZERO:
		dir = auto_move.limit_length(1.0)
		running = auto_run
	var speed := RUN_SPEED if running else WALK_SPEED
	var target := Vector3(dir.x, 0.0, dir.y) * speed
	var hv := Vector3(velocity.x, 0.0, velocity.z).lerp(target, clampf(ACCEL * delta, 0.0, 1.0))
	velocity.x = hv.x
	velocity.z = hv.z
	if is_on_floor():
		velocity.y = -1.0
	else:
		velocity.y -= GRAVITY * delta
	move_and_slide()
	_update_floor()
	_animate(dir, hv.length(), running)


func _update_floor() -> void:
	_floor_name = ""
	for i in get_slide_collision_count():
		var c := get_slide_collision(i)
		if c.get_normal().y > 0.6 and c.get_collider() is Node:
			var n: Node = c.get_collider()
			_floor_name = String(n.get_parent().name) if n.get_parent() else String(n.name)
			return


func _animate(dir: Vector2, hspeed: float, running: bool) -> void:
	if dir.x > 0.15:
		facing = 1
	elif dir.x < -0.15:
		facing = -1
	var side := "right" if facing > 0 else "left"
	if hspeed > 0.35:
		var anim := "walk_" + side
		if sprite.animation != anim:
			var f := sprite.frame
			sprite.play(anim)
			sprite.frame = f       # keep the stride phase when turning around
		sprite.speed_scale = clampf(hspeed / WALK_SPEED, 0.6, 1.9)
		sprite.scale.y = 1.0
		if sprite.frame != _last_frame:
			_last_frame = sprite.frame
			if _last_frame == 0 or _last_frame == 4:
				_footstep(running)
	else:
		if sprite.animation != "idle_" + side:
			sprite.play("idle_" + side)
		sprite.speed_scale = 1.0
		_last_frame = -1
		sprite.scale.y = 1.0 + sin(_t * 2.4) * 0.012   # breathing


func _footstep(running: bool) -> void:
	var vol := -13.0 if running else -16.0
	if _floor_name.begins_with("BridgeDeck"):
		Game.sfx("step_wood", vol + 2.0, randf_range(0.9, 1.1))
	else:
		Game.sfx("step%d" % (randi() % 2), vol, randf_range(0.85, 1.15))


func face(direction: int) -> void:
	facing = direction
	sprite.play("idle_" + ("right" if facing > 0 else "left"))


func teleport(pos: Vector3) -> void:
	global_position = pos
	velocity = Vector3.ZERO
