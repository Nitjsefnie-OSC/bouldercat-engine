extends RefCounted

const LINE := "res://main.tscn"


# A race that is past the countdown, with the rivals far behind.
func alone(t, along := 40.0, side := 0.0) -> Node:
	var main: Node = await t.scene(LINE)
	main.countdown = 0.0
	for i in main.cars.size():
		main.cars[i].place_at(along - i * 300.0, side)
	main._furthest = main.cars[0].travelled
	await t.frames(1)
	return main


## Drives by the numbers of agent_state() alone, as an agent would.
func inputs(state: Dictionary) -> Array:
	var bends: Array = state.bends
	var held := []
	var steer: float = -state.angle * 3.0 - state.side * 0.7 + bends[0] * state.speed * 0.012
	if absf(steer) > 0.12:
		held.append("steer_right" if steer > 0.0 else "steer_left")
	var allowed := INF
	for i in bends.size():
		if absf(bends[i]) > 0.3:
			var distance: float = [12.0, 30.0, 50.0, 75.0, 100.0, 140.0][i]
			allowed = minf(allowed, sqrt(pow(Car.speed_for(100.0 / absf(bends[i])) * 0.92, 2.0) + 36.0 * distance))
	held.append("gas" if state.speed < allowed else "brake")
	return held


func test_a_lap_from_numbers_alone(t) -> void:
	var main: Node = await alone(t, 0.0)
	var frames := 0
	while main.laps.is_empty() and frames < 80 * 60:
		await t.frames(2, inputs(main.agent_state()))
		frames += 2
	t.ok(not main.laps.is_empty(), "no lap in 80 seconds; stopped at %.0f m" % main.cars[0].travelled)
	t.ok(main.bumps <= 3, "%d times against something" % main.bumps)


func test_the_track_can_be_driven(t) -> void:
	var main: Node = await alone(t)
	var road: BcRoad = main.track.road
	var length := road.length()
	for along in range(0, int(length), 5):
		var here := road.at(along)
		var bend := absf(road.bend_at(along))
		t.ok(bend < 1.0 / 25.0, "a bend of %.0f m at %d m is too sharp" % [1.0 / maxf(bend, 0.001), along])
		for other in range(along + 150, mini(int(length), along + int(length) - 150), 10):
			t.ok(here.origin.distance_to(road.at(other).origin) > 60.0, "the road comes too near itself at %d m and %d m" % [along, other])


func test_how_fast_it_goes(t) -> void:
	var main: Node = await alone(t)
	var car: Car = main.cars[0]
	var frames := 0
	while car.speed * 3.6 < 100.0 and frames < 600:
		await t.frames(1, ["gas"])
		frames += 1
	t.near(frames / 60.0, 1.7, 0.4, "seconds from 0 to 100 km/h")
	await t.frames(1)
	frames = 0
	while car.speed > 0.5 and frames < 600:
		await t.frames(1, ["brake"])
		frames += 1
	t.near(frames / 60.0, 0.85, 0.25, "seconds to stand still")


func test_a_slide_gives_a_boost_after_a_while(t) -> void:
	for example: Array in [[0.5, 0], [1.0, 1], [1.7, 2]]:
		var main: Node = await alone(t, 870.0) # In the first hairpin.
		var car: Car = main.cars[0]
		car.speed = 32.0
		await t.frames(8, ["steer_right"])
		for i in int(example[0] * 60.0): # A slide is steered too: into the bend, and against it.
			await t.frames(1, ["drift", "steer_right" if car.side < 0.0 else "steer_left"])
		t.ok(car.drifting == 1, "it slides")
		t.ok(car.slide > 0.28, "the car stands aside: %.2f" % car.slide)
		t.eq(car.tier(), example[1], "after %.1f seconds" % example[0])
		await t.frames(2)
		t.eq(car.boost > 0.0, example[1] > 0)


func test_grass_and_rails(t) -> void:
	var main: Node = await alone(t, 0.0, 7.5)
	var car: Car = main.cars[0]
	t.ok(car.on_grass())
	car.speed = 50.0
	await t.frames(50, ["gas"])
	t.ok(car.speed < 35.0, "grass slows down: %.0f" % car.speed)
	main = await alone(t, 100.0)
	car = main.cars[0]
	car.speed = 50.0
	await t.frames(60, ["gas", "steer_left"])
	t.ok(main.bumps > 0, "it hit the rail")
	t.ok(car.speed > 15.0, "and slides on along it: %.0f" % car.speed)
	t.ok(absf(car.side) < Track.RAIL)


func test_cars_push_each_other_aside(t) -> void:
	var main: Node = await alone(t)
	var a: Car = main.cars[0]
	var b: Car = main.cars[1]
	b.place_at(a.travelled + 1.0, a.side + 0.8)
	await t.frames(40)
	t.ok(absf(b.side - a.side) > 1.8 or absf(b.travelled - a.travelled) > 4.0, "they stand in each other")
	b.place_at(a.travelled + 6.0, a.side)
	a.speed = 40.0
	await t.frames(20)
	t.ok(b.speed > 5.0 and a.speed < 30.0, "the one behind pushes the other: %.0f and %.0f" % [a.speed, b.speed])


func test_rivals_drive_well(t) -> void:
	var main: Node = await alone(t, 0.0)
	var hits := [0]
	for car: Car in main.cars.slice(1):
		car.place_at(-20.0 - 9.0 * main.cars.find(car), 0.0)
		car.bumped.connect(func(strength: float) -> void: hits[0] += int(strength > 6.0))
	await t.frames(60 * 62)
	for car: Car in main.cars.slice(1):
		t.ok(car.travelled > main.track.road.length(), "%s is only at %.0f m after a minute" % [car.name, car.travelled])
	t.ok(hits[0] <= 3, "%d hard hits against the rails" % hits[0])


func test_the_end_of_a_race(t) -> void:
	var length: float = (await alone(t)).track.road.length()
	var main: Node = await alone(t, length * 3.0 - 30.0)
	main.laps.assign([50.0, 50.0])
	main.seconds = 150.0
	main.cars[0].speed = 40.0
	var hour: float = main.sky.hour
	t.ok(hour > 22.0 and main._beam.visible, "it is dark at the end: %.1f" % hour)
	await t.frames(60, ["gas"])
	t.ok(main.agent_done())
	t.eq(main.order[0], main.cars[0])
	t.ok(main.agent_reward() > 10.0)
	t.ok(main.message.visible and main.message.text.begins_with("You won"))
	await t.frames(130)
	await t.frames(2, ["drift"])
	t.ok(not main.agent_done() and main.countdown > 3.0, "a new race")
	t.near(main.sky.hour, 16.9, 0.01)


func test_the_same_race_goes_the_same_way(t) -> void:
	var places := []
	for i in 2:
		var main: Node = await t.scene(LINE)
		main.start()
		await t.frames(60 * 9, ["gas"])
		places.append(main.cars.map(func(car: Car) -> Vector3: return car.position))
	t.eq(places[0], places[1])
