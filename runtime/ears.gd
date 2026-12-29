extends RefCounted
## Writes down which sounds a game plays, when, how loud and how far, for --sound. What comes out of the loudspeaker is in the
## movie that Godot writes at the same time. tools/bouldercat/ears.py puts both together.

const QUIETER := -18.0 # Decibel. Godot cuts off whatever is too loud, so without this nobody could tell how much too loud it was.
const MOST_SECONDS := 20.0 # Of a sound, to tell how it sounds.
const NEVER := -200.0 # Decibel, for a bus that is off, or when nobody listens.
const MOST_SOUNDS := 2000

var tree: SceneTree
var folder: String
var first := 0 # The frame in which the scene began.
var _all: Array[Dictionary] = []
var _now: Array[Dictionary] = [] # Those that still sound.
var _streams := {} # Each stream with its number.
var _amplifier := AudioEffectAmplify.new()


## The last node to get a turn. Whoever plays a sound and frees its player in the same frame would go unnoticed otherwise.
class _Last:
	extends Node
	var ears: RefCounted

	func _init() -> void:
		name = "BouldercatEars"
		process_mode = PROCESS_MODE_ALWAYS
		process_priority = 1 << 30
		process_physics_priority = 1 << 30

	func _physics_process(_delta: float) -> void:
		ears.tree._listen()

	func _process(_delta: float) -> void:
		ears.tree._listen()
		ears.listen()


func _init(harness: SceneTree) -> void:
	tree = harness
	folder = str(harness.job.sound)
	_amplifier.volume_db = QUIETER
	var last := _Last.new()
	last.ears = self
	tree.root.add_child(last, false, Node.INTERNAL_MODE_BACK)


func listen() -> void:
	# As the last effect of all, also when the game adds one of its own.
	var last := AudioServer.get_bus_effect_count(0) - 1
	if last < 0 or AudioServer.get_bus_effect(0, last) != _amplifier:
		for i in range(last, -1, -1):
			if AudioServer.get_bus_effect(0, i) == _amplifier:
				AudioServer.remove_bus_effect(0, i)
		AudioServer.add_bus_effect(0, _amplifier)
	for sound in _now.duplicate():
		var playback: AudioStreamPlayback = sound.playback
		var player: Node = sound.player if is_instance_valid(sound.player) else null
		var there := player != null and player.is_inside_tree()
		var place := playback.get_playback_position()
		if there:
			sound.gain = maxf(sound.gain, gain(player))
		if place != sound.place:
			sound.place = place
			sound.still = 0
			continue
		if there and (player.stream_paused or not player.can_process()):
			continue
		sound.still += 1
		if sound.still < 3: # It is mixed in pieces that are longer than a frame.
			continue
		sound.end = Engine.get_process_frames() - 3
		if playback.is_playing():
			sound.why = "gone" if not there else "again" if player.has_stream_playback() and player.get_stream_playback() != playback else "stopped"
			if sound.why == "gone" and tree.current_scene != sound.scene:
				sound.why = "stopped" # Everything ends with its scene.
		_now.erase(sound)


func began(player: Node, playback: AudioStreamPlayback) -> void:
	if _all.size() >= MOST_SOUNDS or player.stream == null:
		return
	if player.stream not in _streams:
		_streams[player.stream] = _streams.size()
	var sound := {
		"node": str(tree.root.get_path_to(player)) if player.is_inside_tree() else str(player.name), "stream": _streams[player.stream], "frame": Engine.get_process_frames(), "gain": gain(player),
		"pitch": player.pitch_scale, "player": player, "playback": playback, "place": -1.0, "still": 0, "scene": tree.current_scene, "end": null, "why": "",
	}
	_all.append(sound)
	if playback:
		_now.append(sound)


## How much louder or quieter a player makes its stream for who listens: its own volume, the distance and every bus on the way.
func gain(player: Node) -> float:
	var result: float = player.volume_db
	if player.is_inside_tree() and player is AudioStreamPlayer3D:
		var ear: Node3D = player.get_viewport().get_audio_listener_3d()
		if ear == null:
			ear = player.get_viewport().get_camera_3d()
		if ear == null:
			return NEVER
		var away: float = ear.global_position.distance_to(player.global_position)
		var part := maxf(away / player.unit_size, 0.00001)
		match player.attenuation_model:
			AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE:
				result -= linear_to_db(part)
			AudioStreamPlayer3D.ATTENUATION_INVERSE_SQUARE_DISTANCE:
				result -= 2.0 * linear_to_db(part)
			AudioStreamPlayer3D.ATTENUATION_LOGARITHMIC:
				result -= 20.0 * log(part)
		result = minf(result, player.max_db)
		if player.max_distance > 0.0:
			result += linear_to_db(maxf(1.0 - away / player.max_distance, 0.0001))
	elif player.is_inside_tree() and player is AudioStreamPlayer2D:
		var view: Viewport = player.get_viewport()
		var ear: AudioListener2D = view.get_audio_listener_2d()
		var middle: Vector2 = ear.global_position if ear else view.get_canvas_transform().affine_inverse() * (view.get_visible_rect().size / 2.0)
		result += linear_to_db(maxf(pow(maxf(1.0 - middle.distance_to(player.global_position) / player.max_distance, 0.0), player.attenuation), 0.0001))
	var bus := maxi(AudioServer.get_bus_index(player.bus), 0)
	while true:
		if AudioServer.is_bus_mute(bus):
			return NEVER
		result += AudioServer.get_bus_volume_db(bus)
		if bus == 0:
			return maxf(result, -100.0)
		bus = maxi(AudioServer.get_bus_index(AudioServer.get_bus_send(bus)), 0)
	return result


## At the end: every sound that began, and the streams themselves, each in a file of its own.
func write() -> void:
	var rate := AudioServer.get_mix_rate()
	var streams := []
	for stream: AudioStream in _streams:
		var about := {"file": stream.resource_path, "name": stream.resource_name, "seconds": stream.get_length(), "loop": _is_loop(stream)}
		streams.append(about)
		if stream is AudioStreamGenerator or stream is AudioStreamMicrophone or stream is AudioStreamPolyphonic:
			continue # There is nothing in it but what the game puts there.
		var playback := stream.instantiate_playback()
		var left_over := int(minf(about.seconds if about.seconds > 0.0 else MOST_SECONDS, MOST_SECONDS) * rate) + (8 if about.loop else 0) # A little more, to hear whether the end fits the beginning.
		var file := FileAccess.open(folder.path_join("%d.raw" % _streams[stream]), FileAccess.WRITE)
		playback.start()
		while left_over > 0:
			var part := playback.mix_audio(1.0, mini(left_over, 1 << 16))
			if part.is_empty():
				break
			file.store_buffer(part.to_byte_array())
			left_over -= part.size()
	var sounds := []
	for sound in _all:
		sounds.append([sound.node, sound.stream, sound.frame - first, null if sound.end == null else sound.end - first, sound.why, sound.place, snappedf(sound.gain, 0.1), sound.pitch])
	FileAccess.open(folder.path_join("heard.json"), FileAccess.WRITE).store_string(JSON.stringify({"first": first, "rate": rate, "quieter": QUIETER, "streams": streams, "sounds": sounds}))


func _is_loop(stream: AudioStream) -> bool:
	if stream is AudioStreamWAV:
		return stream.loop_mode != AudioStreamWAV.LOOP_DISABLED
	return "loop" in stream and stream.get("loop") == true
