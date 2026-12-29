class_name Sounds
extends Node
## Engine, tires, wind and signals, made here, so the game needs no sound files.

const RATE := 22050
const GEARS := [0.0, 0.24, 0.42, 0.6, 0.78, 1.0] # Parts of the top speed.

var _engine: AudioStreamPlayer
var _tires: AudioStreamPlayer
var _wind: AudioStreamPlayer
var _signals := {}


func _ready() -> void:
	# A motor is a low tone with many higher ones, not all as loud.
	_engine = _player("engine", _loop(0.1, func(t: float) -> float:
		var wave := 0.0
		for i in 7:
			wave += sin(t * TAU * 60.0 * (i + 1) + i * i) * [0.7, 1.0, 0.45, 0.6, 0.2, 0.3, 0.12][i]
		return wave * 0.28), -18.0)
	var random := RandomNumberGenerator.new()
	random.seed = 3
	var last := [0.0]
	_tires = _player("tires", _loop(0.8, func(t: float) -> float:
		last[0] = lerpf(last[0], random.randf_range(-1, 1), 0.35)
		return last[0] * 0.5 + sin(t * TAU * 760.0 + sin(t * TAU * 25.0) * 3.0) * 0.16), -80.0)
	_wind = _player("wind", _loop(1.2, func(_t: float) -> float:
		last[0] = lerpf(last[0], random.randf_range(-1, 1), 0.08)
		return last[0] * 1.6), -80.0)
	for sound: Array in [["ready", [440.0], 0.22], ["go", [880.0], 0.55], ["boost", [220.0, 520.0, 700.0], 0.16], ["lap", [660.0, 880.0], 0.12], ["bump", [130.0, 50.0], 0.09], ["finish", [523.0, 659.0, 784.0, 1047.0], 0.16]]:
		_signals[sound[0]] = _player(sound[0], _tone(sound[1], sound[2], sound[0] in ["boost", "bump"]), -12.0)


func play(sound: String) -> void:
	(_signals[sound] as AudioStreamPlayer).play()


## Fits the sound to what the car does.
func follow(car: Car) -> void:
	if not _engine.playing:
		for player: AudioStreamPlayer in [_engine, _tires, _wind]:
			player.play()
	var fast := clampf(absf(car.speed) / Car.TOP, 0.0, 1.25)
	var gear := 0
	while gear < GEARS.size() - 2 and fast > GEARS[gear + 1]:
		gear += 1
	var turns := inverse_lerp(GEARS[gear] * 0.55, GEARS[gear + 1], fast)
	_engine.pitch_scale = lerpf(_engine.pitch_scale, clampf(0.75 + turns * 1.25 + gear * 0.07 + (0.15 if car.boost > 0.0 else 0.0), 0.5, 2.6), 0.25)
	_engine.volume_db = lerpf(_engine.volume_db, -19.0 + 5.0 * car.gas, 0.1)
	_tires.volume_db = lerpf(_tires.volume_db, -21.0 if car.drifting != 0 and not car.in_air else -60.0, 0.2)
	_wind.volume_db = linear_to_db(maxf(0.0001, fast * fast * 0.16))


func quiet() -> void:
	for player: AudioStreamPlayer in [_engine, _tires, _wind]:
		player.stop()


func _player(title: String, stream: AudioStreamWAV, volume: float) -> AudioStreamPlayer:
	stream.resource_name = title
	var player := AudioStreamPlayer.new()
	player.stream = stream
	player.volume_db = volume
	add_child(player)
	return player


func _loop(length: float, wave: Callable) -> AudioStreamWAV:
	var values := PackedFloat32Array()
	var count := int(RATE * length)
	for i in count + 400:
		values.append(wave.call(float(i) / RATE))
	for i in 400: # The end goes over into the beginning.
		values[i] = lerpf(values[count + i], values[i], i / 400.0)
	values[count] = values[0] # Godot also plays the value at loop_end.
	var stream := _stream(values.slice(0, count + 1))
	stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
	stream.loop_end = count
	return stream


func _tone(notes: Array, length: float, glides: bool) -> AudioStreamWAV:
	var values := PackedFloat32Array()
	var count := int(RATE * length * notes.size())
	var turn := 0.0
	for i in count:
		var where := float(i) / count * notes.size()
		var note := int(where)
		var pitch: float = lerpf(notes[note], notes[mini(note + 1, notes.size() - 1)], where - note) if glides else notes[note]
		turn = fmod(turn + pitch / RATE, 1.0)
		values.append((sin(turn * TAU) * 0.7 + (0.2 if turn < 0.5 else -0.2)) * minf(1.0, i / 60.0) * (1.0 - float(i) / count) * 0.6)
	return _stream(values)


func _stream(values: PackedFloat32Array) -> AudioStreamWAV:
	var data := PackedByteArray()
	data.resize(values.size() * 2)
	for i in values.size():
		data.encode_s16(i * 2, int(clampf(values[i], -1.0, 1.0) * 32000.0))
	var stream := AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = RATE
	stream.data = data
	return stream
