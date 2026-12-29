extends Control
## The speed, the boost of a slide, and a map. The texts are labels in main.tscn.

const TIERS := [Color(1, 1, 1, 0.5), Color(0.35, 0.75, 1.0), Color(1.0, 0.6, 0.15), Color(1.0, 0.25, 0.75)]
const MAP := 130.0

@onready var main: Node3D = owner

var _line := PackedVector2Array()
var _box := Rect2()


func _draw() -> void:
	var car: Car = main.cars[0]
	var font := get_theme_default_font()
	var middle := size - Vector2(120, 105)
	if main._touch:
		middle = Vector2(size.x / 2.0, size.y - (60.0 if size.x > size.y else 270.0))
	var from := PI * 0.8
	var to := PI * 2.2
	var fast := clampf(absf(car.speed) / (Car.TOP + Car.BOOST_TOP), 0.0, 1.0)
	draw_arc(middle, 78.0, from, to, 48, Color(0, 0, 0, 0.35), 12.0, true)
	draw_arc(middle, 78.0, from, lerpf(from, to, fast), 48, Color(1.0, 0.95, 0.85) if car.boost <= 0.0 else TIERS[2], 8.0, true)
	var number := str(roundi(absf(car.speed) * 3.6))
	draw_string_outline(font, middle + Vector2(-60, 14), number, HORIZONTAL_ALIGNMENT_CENTER, 120, 46, 8, Color(0, 0, 0, 0.5))
	draw_string(font, middle + Vector2(-60, 14), number, HORIZONTAL_ALIGNMENT_CENTER, 120, 46)
	draw_string(font, middle + Vector2(-60, 36), "km/h", HORIZONTAL_ALIGNMENT_CENTER, 120, 15, Color(1, 1, 1, 0.75))
	if car.drifting != 0:
		var tier := car.tier()
		var start: float = 0.0 if tier == 0 else Car.BOOSTS[tier - 1][0]
		var full: float = 1.0 if tier == Car.BOOSTS.size() else (car.charge - start) / (Car.BOOSTS[tier][0] - start)
		draw_arc(middle, 92.0, from, lerpf(from, to, full), 48, TIERS[mini(tier + 1, 3)], 6.0, true)
		if tier > 0:
			draw_arc(middle, 100.0, from, to, 48, TIERS[tier], 4.0, true)
	_draw_map()


func _draw_map() -> void:
	var road: BcRoad = main.track.road
	if _line.is_empty():
		for i in 121:
			var place := road.at(road.length() * i / 120.0).origin
			_line.append(Vector2(place.x, place.z))
		_box = Rect2(_line[0], Vector2.ZERO)
		for point in _line:
			_box = _box.expand(point)
	var scale_ := MAP / maxf(_box.size.x, _box.size.y)
	var corner := Vector2(24, size.y - 24 - _box.size.y * scale_) if not main._touch else Vector2(size.x - 24 - _box.size.x * scale_, 24)
	draw_set_transform(corner - _box.position * scale_, 0.0, Vector2.ONE * scale_)
	draw_polyline(_line, Color(0, 0, 0, 0.4), 9.0 / scale_)
	draw_polyline(_line, Color(1, 1, 1, 0.85), 3.5 / scale_)
	for i in range(main.cars.size() - 1, -1, -1):
		var car: Car = main.cars[i]
		draw_circle(Vector2(car.position.x, car.position.z), (7.0 if i == 0 else 5.0) / scale_, Color.WHITE)
		draw_circle(Vector2(car.position.x, car.position.z), (5.0 if i == 0 else 3.8) / scale_, main.COLORS[i % main.COLORS.size()])
	draw_set_transform(Vector2.ZERO)
