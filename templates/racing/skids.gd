class_name Skids
extends MultiMeshInstance3D
## Dark marks that sliding tires leave on the road. There is a fixed number of them; a new one takes the place of the oldest.

const MOST := 1200

var _next := 0
var _last := {} # Of each car: where its two back wheels made their last mark.


func _ready() -> void:
	var quad := PlaneMesh.new()
	quad.size = Vector2(0.24, 1.0) # Each one is made as long as the way since the last.
	var look := StandardMaterial3D.new()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	look.albedo_color = Color(0.02, 0.02, 0.02, 0.4)
	quad.material = look
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = quad
	multimesh.instance_count = MOST
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	custom_aabb = AABB(Vector3(-600, -50, -600), Vector3(1200, 300, 1200))
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	clear()


func clear() -> void:
	for i in MOST:
		multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ZERO), Vector3.ZERO))
	_last.clear()


func mark(car: Car) -> void:
	if car.in_air or car.on_grass() or not (car.drifting != 0 or car.brake > 0.7 and car.speed > 12.0):
		_last.erase(car)
		return
	var here := [car.transform * Vector3(-0.88, 0.035, 1.3), car.transform * Vector3(0.88, 0.035, 1.3)]
	if not _last.has(car):
		_last[car] = here
	var before: Array = _last[car]
	if here[0].distance_to(before[0]) < 0.8:
		return
	_last[car] = here
	for i in 2:
		var way: Vector3 = here[i] - before[i]
		var stand := Basis.looking_at(way.normalized(), car.basis.y)
		multimesh.set_instance_transform(_next, Transform3D(stand * Basis.from_scale(Vector3(1.0, 1.0, way.length())), (here[i] + before[i]) / 2.0))
		_next = (_next + 1) % MOST
