class_name Bot
extends RefCounted
## Plays by the numbers of agent_state() alone, as an agent would: which actions to hold now. It runs to the flag and jumps
## over what is dangerous. It doesn't look for coins.

const HERE := Vector2i(5, 6) # The place of the player in `view`.

var _target := 0.0 # Where to land, as x.


func play(state: Dictionary) -> Array:
	var x: float = state.player.x
	var held := ["move_right"]
	if state.on_floor:
		var column := _where_to_land(state.view)
		if column > HERE.x:
			_target = (floorf(x / 16.0) + column - HERE.x + 0.5) * 16.0
			held.append("jump")
	else:
		if state.velocity.y < 0.0:
			held.append("jump")
		if x > _target + 8.0:
			held[0] = "move_left"
		elif x > _target - 10.0:
			held.remove_at(0)
	return held


# The column in `view` to jump to, or 0 to walk on.
func _where_to_land(view: PackedStringArray) -> int:
	if _is_safe(view, 6) and _is_safe(view, 7) and _floor_at(view, 6) >= HERE.y + 1:
		return 0
	for column in range(HERE.x + 2, view[0].length() - 1):
		if _is_safe(view, column) and _is_safe(view, column + 1):
			return column
	return 0


# The row of the ground in a column that can be reached with a jump, or 0.
func _floor_at(view: PackedStringArray, column: int) -> int:
	for row in range(4, view.size()):
		if view[row][column] in ["#", "="] and view[row - 1][column] not in ["#", "="]:
			return row
	return 0


func _is_safe(view: PackedStringArray, column: int) -> bool:
	var row := _floor_at(view, column)
	if row == 0 or view[row - 1][column] == "^":
		return false
	for near in range(maxi(0, column - 2), mini(view[0].length(), column + 3)):
		if view[row - 1][near] == "e":
			return false
	return true
