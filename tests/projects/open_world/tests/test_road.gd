extends RefCounted

const WINDING := [Vector2(-180, 40), Vector2(-120, -30), Vector2(-40, 20), Vector2(30, -50), Vector2(110, 0), Vector2(190, -60)]


func land(t, height := 30.0) -> Array:
	var main: Node3D = await t.scene("res://main.tscn")
	var walker := Node3D.new()
	main.add_child(walker)
	var ground := BcTerrain.new()
	ground.height = height
	ground.noise_seed = 5
	ground.follow = [walker]
	return [main, walker, ground]


func road_over(ground: BcTerrain, places: Array, closes := false) -> BcRoad:
	var road := BcRoad.new()
	road.terrain = ground
	road.through(places, closes)
	return road


## The height of the triangle of the ground at a place, when its squares are so wide.
func drawn_at(ground: BcTerrain, x: float, z: float, squares: float) -> float:
	var corner := (Vector2(x, z) / squares).floor() * squares
	var part := (Vector2(x, z) - corner) / squares
	var a := ground._drawn_at(corner.x, corner.y, squares)
	var b := ground._drawn_at(corner.x + squares, corner.y, squares)
	var c := ground._drawn_at(corner.x, corner.y + squares, squares)
	var d := ground._drawn_at(corner.x + squares, corner.y + squares, squares)
	return a + (b - a) * part.x + (c - a) * part.y if part.x + part.y < 1.0 else d + (c - d) * (1.0 - part.x) + (b - d) * (1.0 - part.y)


func test_a_road_lies_on_the_ground_without_gap_or_overlap(t) -> void:
	var scene: Array = await land(t)
	var ground: BcTerrain = scene[2]
	var road := road_over(ground, WINDING)
	road.banking = 5.0
	scene[0].add_child(ground)
	scene[0].add_child(road)
	await t.frames(3)
	var space: PhysicsDirectSpaceState3D = scene[0].get_world_3d().direct_space_state
	var worst := 0.0
	var steepest := 0.0
	var highest := [-INF, -INF, -INF, -INF, -INF]
	for along in range(5, int(road.length()) - 5, 7):
		var here := road.at(along)
		scene[1].position = here.origin
		await t.frames(1)
		for side: float in [-4.0, -2.0, 0.0, 3.0, 4.0]:
			var place := road.at(along, side).origin
			t.near(ground.height_at(place.x, place.z), place.y, 0.02, "height_at() is the road")
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(place + Vector3.UP * 5.0, place + Vector3.DOWN * 5.0))
			worst = maxf(worst, absf(hit.position.y - place.y) if hit else INF)
			# What is drawn stays below the road, also where it is drawn coarsely, far away.
			for level in 5:
				var squares := ground.step() * (1 << level)
				highest[level] = maxf(highest[level], drawn_at(ground, place.x, place.z, squares) - place.y)
		var next := road.at(along + 1.0).origin
		steepest = maxf(steepest, absf(next.y - here.origin.y) / Vector2(next.x - here.origin.x, next.z - here.origin.z).length())
		var found := road.find(road.at(along, 3.0).origin)
		t.near(found.x, along, 0.2, "find() is the other way around of at()")
		t.near(found.y, 3.0, 0.05)
	for level in highest.size():
		t.ok(highest[level] < 0.0, "ground in squares of %.0f m comes %.3f m above the road" % [ground.step() * (1 << level), highest[level]])
	t.ok(worst < 0.03, "what you stand on is where the road is")
	t.ok(steepest < tan(deg_to_rad(road.steepest)) + 0.005)
	t.near(ground.height_at(0, 200), ground._natural_at(0, 200), 0.0, "further away nothing changed")


func test_roads_cross_at_the_same_height(t) -> void:
	var scene: Array = await land(t, 40.0)
	var ground: BcTerrain = scene[2]
	scene[0].add_child(ground)
	var main_road := road_over(ground, WINDING)
	scene[0].add_child(main_road)
	var before := main_road.at(180.0).origin
	var side_road := road_over(ground, [Vector2(before.x - 20, before.z - 150), Vector2(before.x, before.z), Vector2(before.x + 30, before.z + 140)])
	side_road.width = 5.0
	scene[0].add_child(side_road)
	await t.frames(2)
	t.near(main_road.at(180.0).origin.y, before.y, 0.001, "the first road stays as it is")
	var crossing := side_road.find(before).x
	t.near(side_road.at(crossing).origin.y, before.y, 0.15)
	# A drive over the side road has no steps in it.
	var last := INF
	for i in range(int(crossing * 2.0) - 100, int(crossing * 2.0) + 100):
		var place := side_road.at(i * 0.5).origin
		var y := ground.height_at(place.x, place.z)
		if last < INF:
			t.ok(absf(y - last) < 0.12, "a step of %.2f m" % absf(y - last))
		last = y
		for side: float in [-2.5, 0.0, 2.5]:
			place = side_road.at(i * 0.5, side).origin
			for level in 3:
				var above := drawn_at(ground, place.x, place.z, ground.step() * (1 << level)) - ground.height_at(place.x, place.z)
				t.ok(above < 0.0, "the ground at level %d is %.3f m above the side road" % [level, above])


func test_hairpins_do_not_disturb_each_other(t) -> void:
	var scene: Array = await land(t)
	var ground: BcTerrain = scene[2]
	ground.shape = func(x: float, _z: float) -> float: return x * 0.25 # A slope that goes up to the right.
	scene[0].add_child(ground)
	var road := road_over(ground, [Vector2(-60, -60), Vector2(-50, 40), Vector2(-30, 60), Vector2(-12, 40), Vector2(-12, -40), Vector2(8, -60), Vector2(26, -40), Vector2(26, 60)])
	road.steepest = 8.0
	scene[0].add_child(road)
	await t.frames(1)
	var most := 0.0
	for x in range(-140, 120):
		for z in range(-80, 80, 4):
			most = maxf(most, absf(ground.height_at(x + 0.5, z) - ground.height_at(x, z)))
	t.ok(most < 1.2, "no cliffs between the arms: %.2f" % most)
	for along in range(5, int(road.length()) - 5, 5):
		for side: float in [-4.0, 4.0]:
			var place := road.at(along, side).origin
			t.near(ground.height_at(place.x, place.z), place.y, 0.06)


func test_trees_stay_off_the_road(t) -> void:
	var scene: Array = await land(t)
	var ground: BcTerrain = scene[2]
	scene[0].add_child(ground)
	var road := road_over(ground, WINDING)
	scene[0].add_child(road)
	var trees := BcScatter.new()
	trees.terrain = ground
	trees.mesh = BoxMesh.new()
	trees.spacing = 3.0
	trees.steepest = 80.0
	scene[0].add_child(trees)
	await t.frames(1)
	var near := 0
	for x in range(-3, 3):
		for z in range(-2, 2):
			for thing in trees.things_in(Vector2i(x, z)):
				var side := absf(road.find(thing.origin).y)
				t.ok(side >= road.width / 2.0 + road.clear - 0.01, "a tree at %.1f m" % side)
				near += int(side < 15.0)
	t.ok(near > 50, "there are trees next to the road: %d" % near)


func test_a_closed_road_and_a_river(t) -> void:
	var main: Node3D = await t.scene("res://main.tscn")
	var ring := BcRoad.new()
	ring.through([Vector2(-50, 0), Vector2(0, -50), Vector2(50, 0), Vector2(0, 50)], true) # From the west over the north: to the right.
	main.add_child(ring)
	t.near(ring.length(), TAU * 50.0, 1.0, "a road without ground follows its line")
	t.near(ring.bend_at(30.0), 1.0 / 50.0, 0.004)
	t.eq(ring.at(ring.length() + 10.0).origin.snappedf(0.01), ring.at(10.0).origin.snappedf(0.01))
	t.near(ring.find(ring.at(-5.0, -2.0).origin).x, ring.length() - 5.0, 0.1)
	t.ok(ring.covers(-50, 0) and not ring.covers(0, 0))
	await t.frames(2)
	var ground := BcTerrain.new()
	ground.height = 5.0
	main.add_child(ground)
	var river := road_over(ground, WINDING)
	river.depth = 3.0
	main.add_child(river)
	await t.frames(1)
	var middle := river.at(150.0).origin
	t.near(ground.height_at(middle.x, middle.z), middle.y - 3.0, 0.05, "the bed is as deep as asked")
	var bank := river.at(150.0, 5.0).origin
	t.near(ground.height_at(bank.x, bank.z), bank.y, 0.05)
