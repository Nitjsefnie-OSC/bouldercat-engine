extends Node
## Five holes, one after the other, and who falls begins at the start. The mistake is behind the last one, so whoever only
## presses keys at random doesn't get there. For the tests of fuzz and same.

const HOLE := 200.0 # From one to the next.
const WIDE := 40.0

var x := 0.0
var height := 0.0
var speed := 0.0
var seconds := 0.0
var holes: Array[String] = ["first", "second", "third", "fourth", "fifth"]


func _ready() -> void:
	add_to_group("agent")


func _physics_process(delta: float) -> void:
	seconds += delta
	x = maxf(0.0, x + 120.0 * delta * Input.get_axis("left", "right"))
	if height <= 0.0 and Input.is_action_just_pressed("jump"):
		speed = 150.0
	speed -= 500.0 * delta
	height = maxf(0.0, height + speed * delta)
	if height <= 0.0 and x > HOLE and fposmod(x, HOLE) < WIDE:
		x = 0.0


func agent_state() -> Dictionary:
	return {"x": x, "seconds": seconds, "before": holes[int(x / HOLE)]}
