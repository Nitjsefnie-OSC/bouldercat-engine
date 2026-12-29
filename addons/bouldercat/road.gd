class_name BcRoad
extends Path3D
## A road along a line. The ground of a BcTerrain becomes flat along it, trees of a BcScatter stay away, and it has a surface
## with painted lines. With a depth it is the bed of a river. What Unreal does with Landscape Splines. See docs/open-worlds.md.
##
## Give it a line with through(), or draw the curve in the editor.

const STEP := 2.0 # About how many meters there are between two points of the line.
const COARSE := 4 # The search for the nearest point begins with one of so many.
const CELL := 16.0 # And only with points that are near this square of ground.
const WIDEST := 32.0 # So much wider it is for the coarsest ground, far away.
const PIECE := 32 # So many steps are drawn as one.

## The ground it goes over. Without it, the road goes where its line goes.
@export var terrain: BcTerrain
@export var width := 8.0
## Flat ground on each side of it. Never less than what the squares of the ground need, so the road is never buried.
@export var shoulder := 2.0
## Over how many meters next to that the ground goes back to what it was.
@export var blend := 14.0
## Let the height come from the ground. Off: the height of the line itself counts.
@export var on_ground := true
## It never goes up or down more than this many degrees. It cuts through hills and stands on banks instead.
@export_range(1.0, 45.0) var steepest := 6.0
## Bumps shorter than this many meters are gone.
@export var smoothing := 40.0
## It is never lower than this, for a road along the sea.
@export var lowest := -1000000.0
## How far it leans in the sharpest bends, in degrees.
@export_range(0.0, 45.0) var banking := 0.0
## No trees and stones this near to its edge.
@export var clear := 3.0
## Above 0 it is the bed of a river, so many meters deep, and nothing is drawn. Put BcWater or BcFlow in it.
@export var depth := 0.0
@export var color := Color(0.17, 0.17, 0.18)
## White lines along the edges and in the middle.
@export var lines := true
## Another surface. Its UV is in meters: across the road, and along it.
@export var material: Material

var _flat := PackedVector2Array() # The points of the line from above.
var _heights := PackedFloat32Array()
var _leans := PackedFloat32Array() # Meters down for each meter to the right.
var _bends := PackedFloat32Array() # 1 / radius. Above 0: to the right.
var _near: Dictionary[Vector2i, PackedInt32Array] = {}
var _least: Dictionary[Vector2i, float] = {} # How far each of those squares is from the line. Saves most of the work.
var _gap := STEP
var _closed := false
var _half := 4.0
var _even := 6.0 # How far from the middle the ground is flat.
var _ready_for := -1 # How many roads go before it, once everything above is worked out.
var _shown := false
var _pieces: Array[MeshInstance3D] = []


func _ready() -> void:
	if terrain:
		terrain.add_road(self)


func _exit_tree() -> void:
	if terrain and is_instance_valid(terrain) and not terrain.is_queued_for_deletion():
		terrain.remove_road(self)


## A smooth line through places, as Vector2(x, z) or Vector3. closes: the end goes on to the beginning, as a race track does.
func through(places: Array, closes := false) -> void:
	var points := PackedVector3Array()
	for place: Variant in places:
		points.append(place if place is Vector3 else Vector3(place.x, 0.0, place.y))
	var made := Curve3D.new()
	made.bake_interval = 0.5
	made.up_vector_enabled = false
	for i in points.size():
		var before := points[posmod(i - 1, points.size()) if closes else maxi(i - 1, 0)]
		var after := points[posmod(i + 1, points.size()) if closes else mini(i + 1, points.size() - 1)]
		var way := (after - before).normalized()
		# With these handles, points on a circle give a circle.
		var back := before - points[i]
		var on := after - points[i]
		made.add_point(points[i], -way * back.length() / (1.5 * (1.0 + maxf(0.0, -way.dot(back.normalized())))), way * on.length() / (1.5 * (1.0 + maxf(0.0, way.dot(on.normalized())))))
	made.closed = closes
	curve = made
	rebuild()


## After a change of the line or a number.
func rebuild() -> void:
	if terrain and is_inside_tree():
		terrain.rebuild()
	forget()


## The length in meters.
func length() -> float:
	_work_out()
	return _gap * _steps()


## A place on the road, so many meters from its beginning and to the right of its middle. It looks along the road, with -z
## forward. On a closed road along goes on after the end.
func at(along: float, side := 0.0) -> Transform3D:
	_work_out()
	var i := _index(along)
	var next := (i + 1) % _flat.size()
	var part := _part(along)
	var way := (_flat[next] - _flat[i]).normalized()
	way = _way(i).slerp(_way(next), part) if _flat.size() > 2 else way
	var right := Vector2(-way.y, way.x)
	var middle := _flat[i].lerp(_flat[next], part)
	var lean := lerpf(_leans[i], _leans[next], part)
	var forward := Vector3(way.x, (_heights[next] - _heights[i]) / _gap, way.y).normalized()
	var aside := Vector3(right.x, -lean, right.y).normalized()
	var place := Vector3(middle.x + right.x * side, lerpf(_heights[i], _heights[next], part) - lean * side, middle.y + right.y * side)
	return Transform3D(Basis(aside, aside.cross(forward), -forward).orthonormalized(), place)


## How far along the road a place is, and how far to the right of its middle: Vector2(along, side).
func find(place: Vector3) -> Vector2:
	_work_out()
	var point := Vector2(place.x, place.z)
	var near: PackedInt32Array = _near.get(_cell(point), PackedInt32Array())
	if near.is_empty():
		near = range(0, _flat.size(), COARSE)
	var best := near[0]
	for i in near:
		if point.distance_squared_to(_flat[i]) < point.distance_squared_to(_flat[best]):
			best = i
	var found := _refine(point, best)
	return Vector2((int(found.x) + found.y) * _gap, found.w)


## How sharp the bend is at a place along the road: 1 / radius in meters, above 0 to the right, 0 where it is straight.
func bend_at(along: float) -> float:
	_work_out()
	var i := _index(along)
	return lerpf(_bends[i], _bends[(i + 1) % _bends.size()], _part(along))


## Whether a place is on it, seen from above. extra: also so many meters next to it.
func covers(x: float, z: float, extra := 0.0) -> bool:
	_work_out()
	var point := Vector2(x, z)
	if _least.get(_cell(point), INF) > _half + extra:
		return false
	for i in _near[_cell(point)]:
		if point.distance_squared_to(_flat[i]) < pow(_half + extra + STEP * COARSE, 2.0) and _refine(point, i).z <= _half + extra:
			return true
	return false


## A strip along the road, for a kerb, a rail or a start line: from and to in meters along it, and each edge as Vector2(meters
## to the right of the middle, meters above the road). Its UV is in meters. You see it from above, or from the middle.
func strip(from: float, to: float, left: Vector2, right: Vector2) -> ArrayMesh:
	var count := maxi(1, ceili((to - from) / STEP))
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	for i in count + 1:
		var along := lerpf(from, to, float(i) / count)
		var here := at(along)
		var a := here * Vector3(left.x, left.y, 0.0)
		var b := here * Vector3(right.x, right.y, 0.0)
		points.append_array([a, b])
		var up := here.basis * Vector3(left.y - right.y, right.x - left.x, 0.0).normalized()
		normals.append_array([up, up])
		uvs.append_array([Vector2(0.0, along), Vector2(left.distance_to(right), along)])
		if i < count:
			indices.append_array([i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3])
	return _mesh_of(points, normals, uvs, indices)


## The height of the ground at a place, when it would be `natural` without this road. BcTerrain calls it on several threads.
## wider is for ground that is drawn coarsely: it is flat over a wider strip.
func ground_at(x: float, z: float, natural: float, wider := 0.0) -> float:
	var cell := Vector2i(floori(x / CELL), floori(z / CELL))
	var even := _even + wider
	if _least.get(cell, INF) >= even + blend:
		return natural
	var point := Vector2(x, z)
	var near := _near[cell]
	# The nearest point of the line. A hill with hairpins has several stretches of road that come near.
	var limit := pow(even + blend + STEP * COARSE, 2.0)
	var best := -1
	var others := PackedInt32Array()
	var last := near.size() - 1
	var before := INF
	var here := point.distance_squared_to(_flat[near[0]])
	for i in near.size():
		var after := point.distance_squared_to(_flat[near[i + 1]]) if i < last else INF
		if here <= before and here < after and here < limit:
			var found := near[i]
			if best < 0:
				best = found
			elif _apart(best, found) > COARSE * 3 and (others.is_empty() or _apart(others[-1], found) > COARSE * 3):
				others.append(found)
			elif _apart(best, found) <= COARSE * 3 and here < point.distance_squared_to(_flat[best]):
				best = found
		before = here
		here = after
	if best < 0:
		return natural
	var found := _refine(point, best)
	if others.is_empty():
		if found.z >= even + blend:
			return natural
		var y := _height_of(found)
		return y if found.z <= even else lerpf(natural, y, 1.0 - smoothstep(even, even + blend, found.z))
	# Each stretch counts for as much as the others leave.
	others.append(best)
	var free := 1.0 # What is left for the natural ground.
	var heights := PackedFloat32Array()
	var weights := PackedFloat32Array()
	var closest := INF
	var height := natural
	for i in others:
		found = _refine(point, i)
		var weight := 1.0 - smoothstep(even, even + blend, found.z)
		heights.append(_height_of(found))
		weights.append(weight)
		free *= 1.0 - weight
		if found.z < closest:
			closest = found.z
			height = heights[-1]
	var total := free
	var sum := natural * free
	for i in heights.size():
		var weight := weights[i]
		for k in heights.size():
			if k != i:
				weight *= 1.0 - weights[k]
		total += weight
		sum += heights[i] * weight
	return sum / total if total > 0.0001 else height


# The height next to the point of the line that _refine() found, or of the bed of a river.
func _height_of(found: Vector4) -> float:
	var i := int(found.x)
	var next := (i + 1) % _flat.size()
	var y := lerpf(_heights[i], _heights[next], found.y) - lerpf(_leans[i], _leans[next], found.y) * clampf(found.w, -_even, _even)
	return y if depth <= 0.0 else y - depth * maxf(0.0, 1.0 - pow(found.z / _half, 2.0))


## The height of ground that is drawn: a bit below the road where it is near, so that it never comes through.
func below(x: float, z: float, height: float, wider: float, lower: float) -> float:
	var cell := Vector2i(floori(x / CELL), floori(z / CELL))
	if depth > 0.0 or _least.get(cell, INF) >= _half + wider + shoulder + 1.0:
		return height
	var point := Vector2(x, z)
	var best := -1
	var least := pow(_half + wider + shoulder + 1.0 + STEP * COARSE, 2.0)
	for i in _near[cell]:
		var distance := point.distance_squared_to(_flat[i])
		if distance < least:
			least = distance
			best = i
	if best < 0:
		return height
	var found := _refine(point, best)
	var near := 1.0 - smoothstep(_half + wider, _half + wider + shoulder + 1.0, found.z)
	if near == 0.0:
		return height
	var edge := at((int(found.x) + found.y) * _gap, clampf(found.w, -_half, _half)).origin
	return lerpf(height, minf(height, terrain.height_at(edge.x, edge.z)) - lower, near)


## Works out the line. BcTerrain calls it with the number of roads that go before this one, where they cross.
func work_out(rank := 0) -> void:
	if _ready_for == rank:
		return
	_ready_for = rank
	_shown = false
	_near.clear()
	_least.clear()
	_closed = curve != null and curve.closed
	_half = width / 2.0
	_even = _half + maxf(shoulder, terrain.step() * 1.5 if terrain else 0.0)
	_flat.clear()
	_heights.clear()
	if curve == null or curve.get_baked_length() < 1.0:
		push_error("BcRoad '%s' needs a line: call through(), or give it a curve." % name)
		_flat = [Vector2(1e9, 1e9), Vector2(1e9, 1e9 + 1000.0)]
		_heights = [0.0, 0.0]
		_leans = [0.0, 0.0]
		_bends = [0.0, 0.0]
		return
	var total := curve.get_baked_length()
	var count := maxi(2, ceili(total / STEP))
	_gap = total / count
	var there := global_transform if is_inside_tree() else transform
	for i in count + (0 if _closed else 1):
		var place := there * curve.sample_baked(i * _gap, true)
		_flat.append(Vector2(place.x, place.z))
		_heights.append(place.y)
	if terrain and on_ground:
		_follow_ground(rank)
	_bends.resize(_flat.size())
	for i in _flat.size():
		var turn := _way(_step(i, -2)).angle_to(_way(_step(i, 2)))
		_bends[i] = turn / (4.0 * _gap)
	_bends = _blur(_bends, 8.0)
	_leans.resize(_flat.size())
	for i in _flat.size():
		_leans[i] = clampf(_bends[i] * 40.0, -1.0, 1.0) * tan(deg_to_rad(banking))
	_leans = _blur(_leans, 30.0)
	var reach := _even + blend + WIDEST + STEP * COARSE
	for i in range(0, _flat.size(), COARSE):
		var from := _cell(_flat[i] - Vector2.ONE * reach)
		var to := _cell(_flat[i] + Vector2.ONE * reach)
		for z in range(from.y, to.y + 1):
			for x in range(from.x, to.x + 1):
				var corner := Vector2(x, z) * CELL
				var distance := _flat[i].distance_to(_flat[i].clamp(corner, corner + Vector2.ONE * CELL))
				if distance <= reach:
					var cell := Vector2i(x, z)
					if not _near.has(cell):
						_near[cell] = PackedInt32Array()
						_least[cell] = INF
					_near[cell].append(i)
					_least[cell] = minf(_least[cell], distance - STEP * COARSE / 2.0) # The line goes on between two points.


## Everything has to be worked out again, because the ground or the line changed.
func forget() -> void:
	_ready_for = -1
	_shown = false


func _work_out() -> void:
	if _ready_for >= 0:
		return
	if terrain:
		terrain.add_road(self)
		terrain.height_at(0.0, 0.0) # Works out all roads, in their order.
	else:
		work_out()


# The height of the ground below, without short bumps, not too steep, and even with the roads that it crosses.
func _follow_ground(rank: int) -> void:
	var natural := PackedFloat32Array()
	for point in _flat:
		natural.append(maxf(terrain.height_before(rank, point.x, point.y), lowest))
	_heights = _blur(natural, smoothing)
	var most := tan(deg_to_rad(steepest)) * _gap
	var low := _heights.duplicate()
	var high := _heights.duplicate()
	var size := _heights.size()
	for i in range(1, size * (2 if _closed else 1)):
		low[i % size] = minf(low[i % size], low[(i - 1) % size] + most)
		high[i % size] = maxf(high[i % size], high[(i - 1) % size] - most)
	for i in range(size * (2 if _closed else 1) - 2, -1, -1):
		low[i % size] = minf(low[i % size], low[(i + 1) % size] + most)
		high[i % size] = maxf(high[i % size], high[(i + 1) % size] - most)
	for i in size:
		_heights[i] = maxf((low[i] + high[i]) / 2.0, lowest)
	_heights = _blur(_heights, smoothing / 2.0)
	# Where it crosses an earlier road it comes to the same height, over 60 meters.
	var changes := PackedFloat32Array()
	changes.resize(size)
	for other in terrain.roads_before(rank):
		var i := 0
		while i < size:
			var first := i
			while i < size and other.covers(_flat[i].x, _flat[i].y, other.shoulder):
				i += 1
			if i > first:
				@warning_ignore("integer_division")
				var middle := (first + i - 1) / 2
				var up := terrain.height_before(rank, _flat[middle].x, _flat[middle].y) - _heights[middle]
				var inside := (i - first) * _gap / 2.0
				for k in size:
					var change := up * (1.0 - smoothstep(inside, inside + 60.0, _apart(k, middle) * _gap))
					if absf(change) > absf(changes[k]):
						changes[k] = change
			i += 1
	for i in size:
		_heights[i] += changes[i]


# The middle of what is around it, three times, which is as good as a bell curve.
func _blur(values: PackedFloat32Array, meters: float) -> PackedFloat32Array:
	var reach := int(meters / _gap / 2.0)
	if reach < 1:
		return values
	var size := values.size()
	for turn in 3:
		var sums := PackedFloat64Array([0.0])
		for i in range(-reach, size + reach):
			sums.append(sums[-1] + values[posmod(i, size) if _closed else clampi(i, 0, size - 1)])
		var result := PackedFloat32Array()
		for i in size:
			result.append((sums[i + 2 * reach + 1] - sums[i]) / (2 * reach + 1))
		values = result
	return values


func _cell(point: Vector2) -> Vector2i:
	return Vector2i(floori(point.x / CELL), floori(point.y / CELL))


func _steps() -> int:
	return _flat.size() if _closed else _flat.size() - 1


func _index(along: float) -> int:
	var i := floori(along / _gap)
	return posmod(i, _flat.size()) if _closed else clampi(i, 0, _flat.size() - 2)


func _part(along: float) -> float:
	return clampf(along / _gap - (floorf(along / _gap) if _closed else float(_index(along))), 0.0, 1.0)


func _step(i: int, by: int) -> int:
	return posmod(i + by, _flat.size()) if _closed else clampi(i + by, 0, _flat.size() - 1)


func _apart(a: int, b: int) -> int:
	var apart := absi(a - b)
	return mini(apart, _flat.size() - apart) if _closed else apart


func _way(i: int) -> Vector2:
	return (_flat[_step(i, 1)] - _flat[_step(i, -1)]).normalized()


## The point of the line nearest to a place, around point i: index, part of the way to the next one, distance, and side.
func _refine(point: Vector2, i: int) -> Vector4:
	var best := i
	var least := INF
	for k in range(1 - COARSE, COARSE):
		var other := _step(i, k)
		var distance := point.distance_squared_to(_flat[other])
		if distance < least:
			least = distance
			best = other
	var found := Vector4(best, 0.0, INF, 0.0)
	for first: int in [_step(best, -1), best]:
		if not _closed and first >= _flat.size() - 1:
			continue
		var a := _flat[first]
		var line := _flat[(first + 1) % _flat.size()] - a
		var part := clampf((point - a).dot(line) / line.length_squared(), 0.0, 1.0)
		var off := point - a - line * part
		if off.length() < found.z:
			found = Vector4(first, part, off.length(), off.length() * signf(line.cross(off)))
	return found


# Drawing.

func _process(_delta: float) -> void:
	if not _shown:
		_work_out()
		_show()


func _show() -> void:
	_shown = true
	for piece in _pieces:
		piece.queue_free()
	_pieces.clear()
	if depth > 0.0 or _flat[0].x > 1e8:
		return
	var count := ceili(float(_steps()) / PIECE)
	var made: Array[Array] = []
	made.resize(count)
	var task := WorkerThreadPool.add_group_task(func(number: int) -> void: made[number] = _make(number), count, -1, true, "BcRoad")
	WorkerThreadPool.wait_for_group_task_completion(task)
	var look := material if material else _paint()
	for arrays in made:
		if (arrays[Mesh.ARRAY_INDEX] as PackedInt32Array).is_empty():
			continue
		var node := MeshInstance3D.new()
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		node.mesh = mesh
		node.material_override = look
		node.top_level = true
		add_child(node, false, Node.INTERNAL_MODE_BACK)
		_pieces.append(node)


# A piece of the surface, on another thread. Its points lie on the ground as height_at() gives it, also where roads cross.
func _make(number: int) -> Array:
	var before: Array[BcRoad] = []
	if terrain:
		before = terrain.roads_before(_ready_for)
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	var sides := PackedFloat32Array([-_half, -_half, -_half * 0.5, 0.0, _half * 0.5, _half, _half])
	var row := sides.size()
	var first := number * PIECE
	var last := mini(first + PIECE, _steps())
	var hidden := PackedByteArray()
	for i in range(first, last + 1):
		var here := at(i * _gap) if _closed or i < _steps() else at(_gap * _steps())
		for k in row:
			var point := here * Vector3(sides[k], 0.0, 0.0)
			var under := false
			if terrain:
				point.y = terrain.height_at(point.x, point.z) - 0.015 * _ready_for
				for other in before:
					under = under or other.covers(point.x, point.z, -0.4)
			hidden.append(1 if under else 0)
			var edge := k == 0 or k == row - 1
			points.append(point - Vector3(0, 0.8 if edge else 0.0, 0))
			normals.append(here.basis.y)
			uvs.append(Vector2(sides[k] + _half, i * _gap))
	for i in last - first:
		for k in row - 1:
			var a := i * row + k
			if hidden[a] + hidden[a + 1] + hidden[a + row] + hidden[a + row + 1] < 4:
				indices.append_array([a, a + row, a + 1, a + 1, a + row, a + row + 1])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	return arrays


func _mesh_of(points: PackedVector3Array, normals: PackedVector3Array, uvs: PackedVector2Array, indices: PackedInt32Array) -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


# Asphalt with lines: a picture of the whole width and 12 meters, made here so that no file is needed.
func _paint() -> StandardMaterial3D:
	const WIDE := 256
	const LONG := 256
	var random := RandomNumberGenerator.new()
	random.seed = 1
	var bytes := PackedByteArray()
	bytes.resize(WIDE * LONG * 3)
	for i in WIDE * LONG:
		var grain := random.randf_range(0.82, 1.18)
		bytes[i * 3] = int(clampf(color.r * grain, 0.0, 1.0) * 255.0)
		bytes[i * 3 + 1] = int(clampf(color.g * grain, 0.0, 1.0) * 255.0)
		bytes[i * 3 + 2] = int(clampf(color.b * grain, 0.0, 1.0) * 255.0)
	var image := Image.create_from_data(WIDE, LONG, false, Image.FORMAT_RGB8, bytes)
	if lines:
		var line := maxi(2, roundi(0.14 / width * WIDE))
		var from := roundi(0.3 / width * WIDE)
		var white := Color(0.86, 0.86, 0.83)
		image.fill_rect(Rect2i(from, 0, line, LONG), white)
		image.fill_rect(Rect2i(WIDE - from - line, 0, line, LONG), white)
		@warning_ignore("integer_division")
		image.fill_rect(Rect2i((WIDE - line) / 2, 0, line, LONG / 3), white)
	image.generate_mipmaps()
	var look := StandardMaterial3D.new()
	look.albedo_texture = ImageTexture.create_from_image(image)
	look.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	look.roughness = 0.92
	# A whole number of times around, so a closed road has no seam.
	look.uv1_scale = Vector3(1.0 / width, maxf(1.0, roundf(length() / 12.0)) / length(), 1.0)
	return look
