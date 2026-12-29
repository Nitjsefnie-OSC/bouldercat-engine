class_name View
extends Camera3D
## The camera behind the car. It looks where the car goes, not where it points, so a slide is something to see.

const BEHIND := 6.4
const ABOVE := 2.3

var car: Car
var opening := 0.0 # 1 at the start of the countdown: the camera comes from the front of the car. 0: behind it.

var _way := 0.0
var _shake := 0.0
var _wide := 62.0
var _time := 0.0


func follow(whom: Car) -> void:
	car = whom
	_way = car.course
	car.bumped.connect(func(strength: float) -> void: _shake = clampf(strength * 0.03, _shake, 0.5))
	car.landed.connect(func(strength: float) -> void: _shake = clampf(strength * 0.02, _shake, 0.3))
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF


func jump() -> void:
	_way = car.course
	_shake = 0.0


func _process(delta: float) -> void:
	if car == null:
		return
	_time += delta
	var here := car.get_global_transform_interpolated()
	_way = lerp_angle(_way, car.course, 1.0 - exp(-7.0 * delta))
	_shake = lerpf(_shake, 0.0, 1.0 - exp(-6.0 * delta))
	var fast := clampf(car.speed / Car.TOP, 0.0, 1.3)
	var turned := _way + smoothstep(0.0, 1.0, opening) * PI * 1.15
	var back := Vector3(sin(turned), 0.0, cos(turned))
	var distance := BEHIND + fast * 0.9 - opening * 1.2
	position = here.origin + back * distance + Vector3.UP * (ABOVE - opening * 1.1)
	var shake := Vector3(sin(_time * 61.0), sin(_time * 47.0 + 1.0), 0.0) * (_shake + 0.012 * fast * fast + (0.03 if car.boost > 0.0 else 0.0))
	look_at(here.origin - back * 6.0 * (1.0 - opening) + Vector3.UP * (0.9 - opening * 0.2) + basis * shake)
	_wide = lerpf(_wide, 60.0 + 16.0 * fast * fast + (9.0 if car.boost > 0.0 else 0.0), 1.0 - exp(-5.0 * delta))
	fov = _wide
