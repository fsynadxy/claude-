extends Node
## Global game state, input map and audio. Autoloaded as `Game`.

signal flower_collected(count: int, total: int)
signal state_changed(state: int)

enum State { TITLE, PLAY, CUTSCENE, ENDING }

const TOTAL_FLOWERS := 8
const HERO_NAME := "小橘"

var state: State = State.TITLE
var flowers: Array[int] = []
var finished := false
var args := {}            # parsed user command-line args (after `--`)

var _music: AudioStreamPlayer
var _ambience: AudioStreamPlayer
var _sfx_pool: Array[AudioStreamPlayer] = []
var _sfx_cache := {}


func _enter_tree() -> void:
	_parse_args()
	_setup_input()
	_setup_audio()


func _parse_args() -> void:
	for a in OS.get_cmdline_user_args():
		var s := String(a).trim_prefix("--")
		if "=" in s:
			var kv := s.split("=", true, 1)
			args[kv[0]] = kv[1]
		else:
			args[s] = true


# ------------------------------------------------------------------ input
func _add_action(action: StringName, keys: Array, pad_buttons: Array = [], axis := -1, axis_dir := 0.0) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.25)
	for k in keys:
		var ev := InputEventKey.new()
		ev.physical_keycode = k
		InputMap.action_add_event(action, ev)
	for b in pad_buttons:
		var jb := InputEventJoypadButton.new()
		jb.button_index = b
		InputMap.action_add_event(action, jb)
	if axis >= 0:
		var jm := InputEventJoypadMotion.new()
		jm.axis = axis
		jm.axis_value = axis_dir
		InputMap.action_add_event(action, jm)


func _setup_input() -> void:
	_add_action(&"move_left", [KEY_A, KEY_LEFT], [JOY_BUTTON_DPAD_LEFT], JOY_AXIS_LEFT_X, -1.0)
	_add_action(&"move_right", [KEY_D, KEY_RIGHT], [JOY_BUTTON_DPAD_RIGHT], JOY_AXIS_LEFT_X, 1.0)
	_add_action(&"move_up", [KEY_W, KEY_UP], [JOY_BUTTON_DPAD_UP], JOY_AXIS_LEFT_Y, -1.0)
	_add_action(&"move_down", [KEY_S, KEY_DOWN], [JOY_BUTTON_DPAD_DOWN], JOY_AXIS_LEFT_Y, 1.0)
	_add_action(&"run", [KEY_SHIFT], [JOY_BUTTON_B])
	_add_action(&"interact", [KEY_E, KEY_SPACE, KEY_ENTER, KEY_Z], [JOY_BUTTON_A])
	_add_action(&"zoom_in", [KEY_EQUAL, KEY_KP_ADD])
	_add_action(&"zoom_out", [KEY_MINUS, KEY_KP_SUBTRACT])
	_add_action(&"toggle_help", [KEY_F1, KEY_H])


# ------------------------------------------------------------------ state
func set_state(s: State) -> void:
	state = s
	state_changed.emit(s)


func collect_flower(id: int) -> void:
	if id in flowers:
		return
	flowers.append(id)
	flower_collected.emit(flowers.size(), TOTAL_FLOWERS)


func has_all_flowers() -> bool:
	return flowers.size() >= TOTAL_FLOWERS


# ------------------------------------------------------------------ audio
func _setup_audio() -> void:
	_music = AudioStreamPlayer.new()
	_music.volume_db = -7.0
	add_child(_music)
	_ambience = AudioStreamPlayer.new()
	_ambience.volume_db = -14.0
	add_child(_ambience)
	for i in 10:
		var p := AudioStreamPlayer.new()
		add_child(p)
		_sfx_pool.append(p)


func play_music(path := "res://assets/audio/bgm.ogg") -> void:
	var s: AudioStream = load(path)
	if s is AudioStreamOggVorbis:
		(s as AudioStreamOggVorbis).loop = true
	if _music.stream == s and _music.playing:
		return
	_music.stream = s
	_music.play()
	var amb: AudioStream = load("res://assets/audio/ambience.ogg")
	if amb is AudioStreamOggVorbis:
		(amb as AudioStreamOggVorbis).loop = true
	_ambience.stream = amb
	_ambience.play()


func fade_music(to_db: float, time := 1.5) -> void:
	create_tween().tween_property(_music, "volume_db", to_db, time)


func sfx(name: String, volume_db := 0.0, pitch := 1.0) -> void:
	if not _sfx_cache.has(name):
		_sfx_cache[name] = load("res://assets/audio/%s.wav" % name)
	var stream: AudioStream = _sfx_cache[name]
	if stream == null:
		return
	for p in _sfx_pool:
		if not p.playing:
			p.stream = stream
			p.volume_db = volume_db
			p.pitch_scale = pitch
			p.play()
			return
