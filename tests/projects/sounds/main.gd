extends Node2D
## Makes one mistake with sound at a time, each in a second of its own.

const RATE := 24000

var frame := 0
var music := tone(220.0, 8.0, 0.1)
var _again: AudioStreamPlayer


func _ready() -> void:
	music.resource_name = "music"


func _physics_process(_delta: float) -> void:
	match frame:
		0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(1, "Off")
			AudioServer.set_bus_mute(1, true)
		60:
			player("Fine", tone(440.0, 0.3, 0.2))
		120: # Three together are 3 x 0.6 = 1.8 as loud as can be: 5.1 dB.
			for sound: String in ["LoudA", "LoudB", "LoudC"]:
				player(sound, tone(500.0, 0.3, 0.6))
		180:
			player("Silent", tone(500.0, 0.3, 0.0))
			player("Muted", tone(510.0, 0.3, 0.3)).bus = &"Off"
		240: # Plays and is gone in the same frame.
			player("Gone", tone(520.0, 0.5, 0.2)).queue_free()
		300:
			_again = player("Again", tone(530.0, 0.5, 0.2))
		306, 312:
			_again.play()
		360:
			player("Covered", tone(3000.0, 0.3, 0.003))
			player("Cover", tone(300.0, 0.3, 0.5))
		420:
			player("Music", music)
		480:
			player("SecondMusic", music)
	frame += 1


func player(title: String, stream: AudioStream) -> AudioStreamPlayer:
	var result := AudioStreamPlayer.new()
	result.name = title
	result.stream = stream
	add_child(result)
	result.play()
	return result


## Begins and ends without a tick.
func tone(pitch: float, seconds: float, loud: float) -> AudioStreamWAV:
	var data := PackedByteArray()
	var count := int(seconds * RATE)
	data.resize(count * 2)
	for i in count:
		var fade := minf(1.0, minf(i, count - i) / (0.005 * RATE))
		data.encode_s16(i * 2, int(sin(TAU * pitch * i / RATE) * loud * fade * 32767.0))
	var stream := AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = RATE
	stream.data = data
	return stream
