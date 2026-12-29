class_name Driver
extends RefCounted
## Drives a car as a player would, through steer, gas, brake and drift. It looks at the road ahead, and at who is in the way.

var skill := 1.0 # How much of what is possible in a bend it dares to use.
var lane := 0.0 # Where it likes to drive on a straight, in meters from the middle.


func drive(car: Car, cars: Array[Car]) -> void:
	var road := car.road
	var half := road.width / 2.0 - 1.6
	var ahead := 9.0 + car.speed * 0.5
	# The inside of the bend that comes, otherwise its own lane.
	var bend := road.bend_at(car.along + ahead * 1.3)
	var aim := lerpf(lane, signf(bend) * half, clampf(absf(bend) * 45.0, 0.0, 1.0))
	for other in cars:
		var distance := wrapf(other.along - car.along, -road.length() / 2.0, road.length() / 2.0)
		if other != car and distance > 0.0 and distance < 9.0 + maxf(0.0, car.speed - other.speed) * 1.2 and absf(other.side - aim) < 2.4:
			aim = other.side + (2.6 if other.side < 0.0 else -2.6)
	var target := road.at(car.along + ahead, clampf(aim, -half, half)).origin - car.position
	var error := wrapf(car.course - atan2(-target.x, -target.z), -PI, PI)
	car.steer = clampf(error * 3.2, -1.0, 1.0)
	# As fast as it can still brake for every bend ahead.
	var allowed := INF
	for step in range(0, 9):
		var distance := step * 10.0
		var sharp := absf(road.bend_at(car.along + distance))
		if sharp > 0.002:
			allowed = minf(allowed, sqrt(pow(Car.speed_for(1.0 / sharp) * skill, 2.0) + 2.0 * Car.BRAKE * 0.6 * distance))
	car.gas = 1.0 if car.speed < allowed else 0.0
	car.brake = clampf((car.speed - allowed) / 4.0, 0.0, 1.0)
	# A long bend is worth a slide, until the second boost.
	var here := road.bend_at(car.along + car.speed * 0.3)
	if car.drifting != 0:
		car.drift = signf(here) == car.drifting and absf(here) > 1.0 / 120.0 and car.charge < Car.BOOSTS[1][0] + 0.1 and absf(car.side) < half + 1.2
	else:
		car.drift = skill > 0.9 and absf(here) > 1.0 / 75.0 and signf(car.steer) == signf(here) and absf(car.steer) > 0.35 and absf(road.bend_at(car.along + car.speed)) > 1.0 / 90.0
