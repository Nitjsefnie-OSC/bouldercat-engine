class_name CarLook
extends Node3D
## What a car looks like: body, wheels, lights, smoke and sparks. All of it is made here. The driving is in car.gd.

const WHEELS := [Vector3(-0.86, 0.34, -1.32), Vector3(0.86, 0.34, -1.32), Vector3(-0.88, 0.34, 1.3), Vector3(0.88, 0.34, 1.3)]
const TIERS := [Color(1, 1, 1, 0), Color(0.35, 0.75, 1.0), Color(1.0, 0.6, 0.15), Color(1.0, 0.25, 0.75)]
## From the nose to the tail: z, half the width, the lowest and the highest point of the side.
const BODY := [[-2.16, 0.62, 0.3, 0.47], [-2.02, 0.84, 0.2, 0.56], [-1.6, 0.94, 0.17, 0.68], [-1.0, 0.93, 0.17, 0.75], [-0.4, 0.89, 0.17, 0.79], [0.4, 0.89, 0.17, 0.82],
	[0.95, 0.94, 0.17, 0.87], [1.45, 0.97, 0.19, 0.91], [1.9, 0.92, 0.27, 0.9], [2.1, 0.84, 0.38, 0.84]]

const SMOKE := Color(0.82, 0.82, 0.85, 0.24)

static var _shared := {}

var car: Car
var color := Color.RED
var dark := 0.0 ## 1 at night. Smoke has no light of its own.
var _wheels: Array[Node3D] = []
var _turned := 0.0
var _tail: StandardMaterial3D
var _flames: MeshInstance3D
var _smoke: CPUParticles3D
var _sparks: CPUParticles3D
var _squash := 0.0
var _before := 0.0
var _pitch := 0.0
var _roll := 0.0


func _ready() -> void:
	var paint := StandardMaterial3D.new()
	paint.albedo_color = color
	paint.metallic = 0.35
	paint.roughness = 0.28
	paint.clearcoat_enabled = true
	paint.clearcoat = 0.8
	paint.clearcoat_roughness = 0.08
	_part(_once("body", _make_body), paint)
	_part(_once("roof", func() -> Mesh: return _cabin(true)), paint)
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color(0.03, 0.04, 0.05)
	glass.roughness = 0.06
	glass.metallic = 0.4
	_part(_once("glass", func() -> Mesh: return _cabin(false)), glass)
	_part(_once("trim", _make_trim), null)
	_part(_once("heads", func() -> Mesh: return _pair(Shapes.box(0.34, 0.09, 0.1), Vector3(0.58, 0.53, -2.05), 14.0)), Shapes.glow(Color(1.0, 0.97, 0.88), 2.0))
	_tail = Shapes.glow(Color(1.0, 0.08, 0.05), 1.0)
	_part(_once("tail", func() -> Mesh: return Shapes.join([[Shapes.box(1.5, 0.07, 0.06), Shapes.at(0, 0.74, 2.09), Color.WHITE]])), _tail)
	for place: Vector3 in WHEELS:
		var wheel := _part(_once("wheel", _make_wheel), null)
		wheel.position = place
		_wheels.append(wheel)
	var fire := StandardMaterial3D.new()
	fire.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fire.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	fire.albedo_color = Color(1.0, 0.55, 0.2)
	_flames = _part(_once("flames", func() -> Mesh: return _pair(Shapes.cone(0.0, 0.13, 1.0), Vector3(0.45, 0.32, 2.6), 0.0, Vector3(90, 0, 0))), fire)
	_flames.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_flames.hide()
	_smoke = _particles(64, 1.2, 1.6, SMOKE)
	_smoke.scale_amount_curve = Curve.new()
	_smoke.scale_amount_curve.add_point(Vector2(0, 0.6))
	_smoke.scale_amount_curve.add_point(Vector2(1, 2.2))
	_smoke.scale_amount_curve.max_value = 2.5
	_smoke.gravity = Vector3(0, 0.8, 0)
	_sparks = _particles(18, 0.35, 0.09, Color.WHITE)
	_sparks.initial_velocity_min = 3.0
	_sparks.initial_velocity_max = 7.0
	_sparks.gravity = Vector3(0, -9, 0)
	car.landed.connect(func(strength: float) -> void: _squash = -clampf(strength * 0.02, 0.0, 0.25))
	car.boosted.connect(func(_tier: int) -> void: _squash = 0.12)


func _physics_process(delta: float) -> void:
	# Not in the way when it is right in front of the camera.
	var camera := get_viewport().get_camera_3d()
	visible = camera == null or camera.global_position.distance_to(global_position) > 5.0
	_turned = fmod(_turned + car.speed / WHEELS[0].y * delta, TAU)
	for i in 4:
		_wheels[i].basis = Basis(Vector3.UP, -(car.steer * 0.42 - car.slide * 0.8) if i < 2 else 0.0) * Basis(Vector3.RIGHT, -_turned)
	var pushed := (car.speed - _before) / delta
	_before = car.speed
	_pitch = lerpf(_pitch, clampf(pushed * 0.0016, -0.05, 0.045), 0.15)
	_roll = lerpf(_roll, clampf(car.steer * car.speed * 0.0012 + car.slide * 0.06, -0.09, 0.09), 0.15)
	_squash = lerpf(_squash, 0.0, 0.14)
	rotation = Vector3(_pitch, 0.0, _roll)
	scale = Vector3(1.0 - _squash * 0.4, 1.0 + _squash, 1.0 - _squash * 0.4)
	_tail.emission_energy_multiplier = 5.0 if car.brake > 0.0 else 1.2
	_flames.visible = car.boost > 0.0
	_flames.scale.z = 0.7 + 0.3 * sin(car.travelled * 1.7)
	_smoke.color = SMOKE.darkened(dark * 0.8)
	_smoke.emitting = car.drifting != 0 and not car.in_air
	var tier := car.tier()
	_sparks.emitting = tier > 0
	_sparks.color = TIERS[tier]


func _part(mesh: Mesh, look: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = look
	add_child(node)
	return node


# All cars have the same meshes, only the paint is their own.
static func _once(name_: String, make: Callable) -> Mesh:
	if not _shared.has(name_):
		_shared[name_] = make.call()
	return _shared[name_]


static func _pair(mesh: PrimitiveMesh, place: Vector3, turned: float, tilted := Vector3.ZERO) -> Mesh:
	return Shapes.join([[mesh, Shapes.at(place.x, place.y, place.z, tilted - Vector3(0, turned, 0)), Color.WHITE], [mesh, Shapes.at(-place.x, place.y, place.z, tilted + Vector3(0, turned, 0)), Color.WHITE]])


func _particles(amount: int, seconds: float, size: float, tint: Color) -> CPUParticles3D:
	var ball := QuadMesh.new()
	ball.size = Vector2.ONE * size
	ball.center_offset.y = size * 0.4 # It grows up from the road, not into it.
	var look := StandardMaterial3D.new()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	look.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	look.billboard_keep_scale = true # Without it nothing grows, and what isn't there yet is a black spot.
	look.vertex_color_use_as_albedo = true
	var round_ := GradientTexture2D.new()
	round_.width = 32
	round_.height = 32
	round_.fill = GradientTexture2D.FILL_RADIAL
	round_.fill_from = Vector2(0.5, 0.5)
	round_.fill_to = Vector2(1.0, 0.5)
	round_.gradient = Gradient.new()
	round_.gradient.offsets = PackedFloat32Array([0.0, 0.5, 1.0]) # Soft at the edge.
	round_.gradient.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.45), Color(1, 1, 1, 0)])
	look.albedo_texture = round_
	ball.material = look
	var result := CPUParticles3D.new()
	result.mesh = ball
	result.amount = amount
	result.lifetime = seconds
	result.emitting = false
	result.local_coords = false
	result.use_fixed_seed = true
	result.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	result.emission_box_extents = Vector3(0.8, 0.05, 0.1)
	result.position = Vector3(0, 0.15, 1.5)
	result.direction = Vector3(0, 0.4, 1)
	result.spread = 35.0
	result.initial_velocity_max = 2.0
	result.color = tint
	result.color_ramp = Gradient.new()
	result.color_ramp.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0)])
	result.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(result)
	return result


static func _make_body() -> Mesh:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings := []
	for part: Array in BODY:
		var z: float = part[0]
		var w: float = part[1]
		var low: float = part[2]
		var top: float = part[3]
		rings.append([Vector3(0, low, z), Vector3(w * 0.86, low, z), Vector3(w * 0.98, low + 0.1, z), Vector3(w, lerpf(low, top, 0.55), z), Vector3(w * 0.96, top - 0.05, z), Vector3(w * 0.84, top + 0.01, z), Vector3(0, top + 0.05, z)])
	for i in rings.size() - 1:
		for k in 6:
			tool.set_smooth_group([0, 1, 1, 1, 2, 2][k])
			_quad(tool, rings[i][k], rings[i + 1][k], rings[i][k + 1], rings[i + 1][k + 1])
	tool.set_smooth_group(3)
	for k in 6:
		_quad(tool, Vector3(0, rings[0][k].y, BODY[0][0]), rings[0][k], Vector3(0, rings[0][k + 1].y, BODY[0][0]), rings[0][k + 1])
		_quad(tool, rings[-1][k], Vector3(0, rings[-1][k].y, BODY[-1][0]), rings[-1][k + 1], Vector3(0, rings[-1][k + 1].y, BODY[-1][0]))
	tool.generate_normals()
	return tool.commit()


# A square on the right side of the car, and the same one on the left.
static func _quad(tool: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	const OTHER := Vector3(-1, 1, 1)
	for point: Vector3 in [a, b, c, c, b, d]:
		tool.add_vertex(point)
	for point: Vector3 in [a, c, b, b, c, d]:
		tool.add_vertex(point * OTHER)


# The windows, or only the roof on top of them.
static func _cabin(roof: bool) -> Mesh:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var wide := 0.8
	var line := [[-0.95, 0.76, 0.7], [-0.12, 1.19, 0.58], [0.62, 1.2, 0.57], [1.62, 0.92, 0.62]] # z, height, half the width there.
	for i in 3:
		var a: Array = line[i]
		var b: Array = line[i + 1]
		if roof:
			if i == 1:
				tool.set_smooth_group(0)
				_quad(tool, Vector3(a[2] + 0.02, a[1] - 0.02, a[0] - 0.05), Vector3(b[2] + 0.02, b[1] - 0.02, b[0] + 0.08), Vector3(0, a[1] + 0.045, a[0] - 0.05), Vector3(0, b[1] + 0.045, b[0] + 0.08))
			continue
		tool.set_smooth_group(1)
		_quad(tool, Vector3(wide, 0.74, a[0]), Vector3(wide, 0.78, b[0]), Vector3(a[2], a[1], a[0]), Vector3(b[2], b[1], b[0]))
		tool.set_smooth_group(2 + i)
		_quad(tool, Vector3(a[2], a[1], a[0]), Vector3(b[2], b[1], b[0]), Vector3(0, a[1] + 0.03, a[0]), Vector3(0, b[1] + 0.03, b[0]))
	tool.generate_normals()
	return tool.commit()


static func _make_trim() -> Mesh:
	var black := Color(0.05, 0.05, 0.055)
	var parts := [[Shapes.box(1.76, 0.05, 0.5), Shapes.at(0, 0.18, -2.0), black], [Shapes.box(1.5, 0.2, 0.1), Shapes.at(0, 0.4, 2.08), black],
		[Shapes.box(1.7, 0.05, 0.36), Shapes.at(0, 1.13, 1.95, Vector3(8, 0, 0)), black], [Shapes.box(0.05, 0.26, 0.2), Shapes.at(0.6, 1.0, 1.93), black], [Shapes.box(0.05, 0.26, 0.2), Shapes.at(-0.6, 1.0, 1.93), black],
		[Shapes.box(1.0, 0.12, 0.08), Shapes.at(0, 0.36, -2.14), black]]
	for x: float in [-0.45, 0.45]:
		parts.append([Shapes.cone(0.07, 0.07, 0.2, 10), Shapes.at(x, 0.32, 2.12, Vector3(90, 0, 0)), Color(0.6, 0.6, 0.62)])
	for place: Vector3 in WHEELS: # The dark hole that a wheel stands in.
		parts.append([Shapes.cone(0.41, 0.41, 0.3, 24), Shapes.at(place.x * 0.93, place.y + 0.03, place.z, Vector3(0, 0, 90)), black])
	for x: float in [-0.98, 0.98]:
		parts.append([Shapes.box(0.2, 0.12, 0.1), Shapes.at(x, 0.9, -0.55), black])
	return Shapes.join(parts)


static func _make_wheel() -> Mesh:
	var parts := [[Shapes.cone(0.34, 0.34, 0.27, 24), Shapes.at(0, 0, 0, Vector3(0, 0, 90)), Color(0.07, 0.07, 0.075)], [Shapes.cone(0.24, 0.24, 0.3, 16), Shapes.at(0, 0, 0, Vector3(0, 0, 90)), Color(0.16, 0.16, 0.17)]]
	for i in 5:
		parts.append([Shapes.box(0.32, 0.23, 0.06), Transform3D(Basis(Vector3.RIGHT, i * TAU / 5.0), Vector3.ZERO) * Shapes.at(0, 0.11, 0), Color(0.78, 0.79, 0.82)])
	return Shapes.join(parts)
