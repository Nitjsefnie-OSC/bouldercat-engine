class_name Car
extends Node3D
## A car that drives by numbers, without the physics engine: where the road goes, it goes. That is steady at 200 km/h, the
## same on every computer, and easy to tune. Whoever drives sets steer, gas, brake and drift. See docs/racing-games.md.

signal bumped(strength: float)
signal landed(strength: float)
signal boosted(tier: int)

const TOP := 56.0 # Meters per second; times 3.6 for km/h.
const PUSH := 21.0 # How fast it speeds up from a standstill. Less and less towards the top.
const BRAKE := 34.0
const ROLL := 5.0 # Slows down by itself without gas.
const BACK := 9.0 # The highest speed in reverse.
const GRASS := 0.5 # The part of the top speed that is left next to the road.
## How wide a turn is in meters with the wheel fully turned, at some speeds. This is what makes a car easy or hard to drive.
const TURNS := [[0.0, 6.0], [10.0, 10.0], [20.0, 20.0], [35.0, 42.0], [50.0, 78.0], [70.0, 130.0]]
const WHEEL := 7.0 # How fast the wheels turn: from straight to the end in 1 / 7 second.
const DRIFT_FROM := 16.0 # Slower than this it doesn't slide.
const DRIFT_TURN := [0.45, 1.65] # How sharp a slide turns, steering out of it and into it.
const DRIFT_ANGLE := 0.5 # How far the car stands aside, in radians.
## So long a slide gives a boost, and so long the boost lasts, in seconds.
const BOOSTS := [[0.8, 0.7], [1.7, 1.4], [2.8, 2.3]]
const BOOST_TOP := 14.0 # So much faster it goes.
const BOOST_PUSH := 45.0
const FALLS := 22.0 # Gravity. More than real: a car that hangs in the air can't steer.
const SIZE := Vector3(1.9, 1.25, 4.2)

# What the driver does.
var steer := 0.0 # -1 left, 1 right.
var gas := 0.0
var brake := 0.0
var drift := false

var road: BcRoad
var wall := 7.0 # How far from the middle of the road it can come.
var pace := 1.0 # A part of the top speed: rivals are a bit slower or faster.
var tow := 0.0 # In the wake of another car, 0 to 1.

var speed := 0.0
var course := 0.0 # The way it goes, around y.
var slide := 0.0 # How far the car stands aside from that. Above 0: to the right.
var along := 0.0
var side := 0.0
var travelled := 0.0 # Meters along the road since the start line, all laps together.
var drifting := 0 # -1 or 1 while it slides to that side.
var charge := 0.0 # Seconds of the slide, a bit more when steering into it.
var boost := 0.0 # Seconds that are left.
var in_air := false

var _wheel := 0.0
var _rises := 0.0
var _road_way := 0.0


## Puts it on the road, standing still.
func place_at(where: float, aside: float) -> void:
	along = fposmod(where, road.length())
	side = aside
	travelled = where
	speed = 0.0
	slide = 0.0
	drifting = 0
	charge = 0.0
	boost = 0.0
	tow = 0.0
	in_air = false
	_wheel = 0.0
	_rises = 0.0
	var spot := road.at(along, side)
	course = spot.basis.get_euler().y
	position = spot.origin
	_stand(spot)
	reset_physics_interpolation()


## One step. main.gd calls it for every car, so that they all move in the same order.
func move(delta: float) -> void:
	_wheel = move_toward(_wheel, clampf(steer, -1.0, 1.0), WHEEL * delta)
	_slide(delta)
	_speed_up(delta)
	var turn := _wheel
	if drifting != 0:
		turn = drifting * remap(_wheel * drifting, -1.0, 1.0, DRIFT_TURN[0], DRIFT_TURN[1])
	if not in_air:
		course -= turn * speed / radius_at(absf(speed)) * delta
	position += Vector3(-sin(course), 0.0, -cos(course)) * speed * delta
	var found := road.find(position)
	var went := wrapf(found.x - along, -road.length() / 2.0, road.length() / 2.0)
	along = found.x
	side = found.y
	travelled += went
	_stay_between_the_walls()
	var spot := road.at(along, side)
	_fall_or_drive(spot.origin.y, delta)
	_stand(spot)


## The smallest circle it can drive at a speed, in meters.
static func radius_at(at_speed: float) -> float:
	for i in range(1, TURNS.size()):
		if at_speed <= TURNS[i][0]:
			return remap(at_speed, TURNS[i - 1][0], TURNS[i][0], TURNS[i - 1][1], TURNS[i][1])
	return TURNS[-1][1] * at_speed / TURNS[-1][0]


## The highest speed in a bend, the other way around of radius_at().
static func speed_for(radius: float) -> float:
	for i in range(1, TURNS.size()):
		if radius <= TURNS[i][1]:
			return maxf(4.0, remap(radius, TURNS[i - 1][1], TURNS[i][1], TURNS[i - 1][0], TURNS[i][0]))
	return INF


## Which boost the slide has earned until now: 0 is none.
func tier() -> int:
	var found := 0
	for i in BOOSTS.size():
		if charge >= BOOSTS[i][0]:
			found = i + 1
	return found


func on_grass() -> bool:
	return absf(side) > road.width / 2.0 + 0.4


## Which way the road goes here, compared to the car: 0 is straight ahead, above 0 the car points to the right of it.
func angle() -> float:
	return wrapf(_road_way - course, -PI, PI)


func give_boost(which: int) -> void:
	if which > 0:
		boost = maxf(boost, BOOSTS[which - 1][1])
		boosted.emit(which)


func _slide(delta: float) -> void:
	if drifting == 0 and drift and absf(_wheel) > 0.25 and speed > DRIFT_FROM and not in_air and not on_grass():
		drifting = 1 if _wheel > 0.0 else -1
		charge = 0.0
	elif drifting != 0 and (not drift or speed < DRIFT_FROM * 0.7 or on_grass()):
		if not drift:
			give_boost(tier())
		drifting = 0
		charge = 0.0
	if drifting != 0 and not in_air:
		charge += delta * (1.0 + 0.4 * maxf(0.0, _wheel * drifting))
	var goal := drifting * (DRIFT_ANGLE + 0.18 * _wheel * drifting) if drifting != 0 else _wheel * 0.05 * minf(1.0, absf(speed) / 20.0)
	slide = lerpf(slide, goal, 1.0 - exp(-(6.0 if drifting != 0 else 9.0) * delta))


func _speed_up(delta: float) -> void:
	if in_air:
		return
	var top := TOP * pace * (GRASS if on_grass() else 1.0) * (1.0 + 0.06 * tow)
	var push := PUSH
	if boost > 0.0:
		boost -= delta
		top = TOP * pace + BOOST_TOP
		push = BOOST_PUSH
	if speed > top:
		speed = maxf(top, speed - (6.0 + (speed - top) * 1.6) * delta)
	elif gas > 0.0 and brake <= 0.0 or boost > 0.0:
		speed += push * (1.0 - 0.94 * pow(maxf(speed, 0.0) / top, 1.6)) * delta * (1.0 if boost > 0.0 else gas)
	if brake > 0.0:
		speed = maxf(speed - BRAKE * brake * delta, 0.0) if speed > 0.0 else maxf(speed - PUSH * 0.5 * brake * delta, -BACK)
	elif gas <= 0.0 and boost <= 0.0:
		speed = move_toward(speed, 0.0, ROLL * delta)
	# Tires that turn slow it down a bit, and so does a hill.
	speed -= speed * absf(_wheel) * (0.05 if drifting != 0 else 0.1) * delta
	speed -= road.at(along).basis.z.y * -9.8 * 0.6 * delta * signf(cos(angle()))


func _stay_between_the_walls() -> void:
	var here := road.at(along)
	_road_way = here.basis.get_euler().y
	if absf(side) <= wall:
		return
	var outside := signf(side)
	side = outside * wall
	position = road.at(along, side).origin * Vector3(1, 0, 1) + Vector3(0, position.y, 0)
	var into := sin(angle()) * outside * speed # How fast it goes into the wall.
	if into <= 0.0:
		return
	bumped.emit(into)
	speed -= signf(speed) * minf(absf(speed), into * 0.55)
	# It slides on along the wall, and turns away from it a little.
	if speed > 0.0:
		course = _road_way + outside * 0.04 if cos(angle()) > 0.0 else _road_way + PI - outside * 0.04
	drifting = 0
	charge = 0.0


func _fall_or_drive(ground: float, delta: float) -> void:
	var fallen := position.y + (_rises - FALLS * delta) * delta
	if fallen > ground + 0.02:
		_rises -= FALLS * delta
		position.y = fallen
		in_air = true
		return
	if in_air:
		in_air = false
		landed.emit(absf(_rises))
	_rises = clampf((ground - position.y) / delta, -20.0, 20.0)
	position.y = ground


func _stand(spot: Transform3D) -> void:
	var up := spot.basis.y
	var facing := course - slide
	var ahead := Vector3(-sin(facing), 0.0, -cos(facing))
	basis = Basis.looking_at(ahead.slide(up).normalized(), up)
