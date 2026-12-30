extends RefCounted
## Lets the game play itself: asks agent_play() in each frame what a player would do now.

const PARTS := ["actions", "keys", "mouse", "gamepad"]
const HELD_ON := 12 # Frames. Somebody with less skill goes on for this long with what the hands were doing.

var tree: SceneTree # runtime/harness.gd
var recorded: Array[Dictionary] = [] # What was done, as steps that need no agent_play().
var _chance := RandomNumberGenerator.new() # Not that of the game, which must do the same with and without this.
var _now := {}
var _left := 0
var _late := false
var _told := false


func _init(harness: SceneTree) -> void:
	tree = harness


func begin(from: int) -> void:
	_chance.seed = from
	_now = {}
	_left = 0
	recorded.clear()


func are_there() -> bool:
	return not tree._agents("agent_play").is_empty()


## The input for the next frame. Skill goes from 0 to 1, or is true.
func input(skill: Variant) -> Dictionary:
	var wanted := {}
	for node: Node in tree._agents("agent_play"):
		_add(node, node.agent_play(), wanted)
	wanted = tree._plain(wanted) # With as many decimals as in an answer, so that the recorded steps do exactly the same.
	if _left == 0:
		_left = HELD_ON
		_late = _chance.randf() >= float(skill)
	_left -= 1
	if _late:
		wanted = _now
	_now = wanted
	if not recorded.is_empty() and recorded.back().merged({"frames": 0}, true) == wanted.merged({"frames": 0}) and not wanted.has("mouse"):
		recorded.back().frames += 1
	else:
		recorded.append({"frames": 1}.merged(wanted.duplicate(true)))
	return wanted


func _add(node: Node, given: Variant, wanted: Dictionary) -> void:
	var step := {}
	if given is Dictionary and not given.is_empty() and given.keys().all(func(name: Variant) -> bool: return str(name) in PARTS):
		step = given
	elif given is Dictionary or given is Array or given is PackedStringArray:
		step = {"actions": given}
	elif given != null and not _told: # Nothing at all comes from a script error, and that is told already.
		_told = true
		tree._send({"event": "problem", "code": "bad_play", "message": "agent_play() of %s gives %s." % [tree.root.get_path_to(node), var_to_str(given).left(80)], "hint": "It gives what to hold now: [\"jump\"], {\"move_left\": 0.5}, or a step such as {\"mouse\": {\"x\": 100, \"y\": 40, \"click\": \"left\"}}."})
	for part: String in step:
		if part == "actions":
			var held: Dictionary = wanted.get_or_add("actions", {})
			for name: Variant in step.actions:
				var strength := float(step.actions[name]) if step.actions is Dictionary else 1.0
				if strength != 0.0:
					held[str(name)] = strength
			if held.is_empty():
				wanted.erase("actions")
		elif step[part]:
			wanted[part] = step[part]
