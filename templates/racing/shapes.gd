class_name Shapes
extends RefCounted
## Makes one mesh of simple shapes with colors, so that a tree or a house is drawn in one go and needs no file.


## Each part is [mesh, where, color].
static func join(parts: Array) -> ArrayMesh:
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	for part: Array in parts:
		var arrays := (part[0] as PrimitiveMesh).get_mesh_arrays()
		var place: Transform3D = part[1]
		var straight := place.basis.inverse().transposed()
		for index: int in arrays[Mesh.ARRAY_INDEX]:
			indices.append(index + points.size())
		for point: Vector3 in arrays[Mesh.ARRAY_VERTEX]:
			points.append(place * point)
			colors.append(part[2])
		for normal: Vector3 in arrays[Mesh.ARRAY_NORMAL]:
			normals.append((straight * normal).normalized())
	var all := []
	all.resize(Mesh.ARRAY_MAX)
	all[Mesh.ARRAY_VERTEX] = points
	all[Mesh.ARRAY_NORMAL] = normals
	all[Mesh.ARRAY_COLOR] = colors
	all[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, all)
	mesh.surface_set_material(0, paint())
	return mesh


static func at(x: float, y: float, z: float, turned := Vector3.ZERO, size := Vector3.ONE) -> Transform3D:
	return Transform3D(Basis.from_euler(turned * PI / 180.0) * Basis.from_scale(size), Vector3(x, y, z))


static func box(x: float, y: float, z: float) -> BoxMesh:
	var mesh := BoxMesh.new()
	mesh.size = Vector3(x, y, z)
	return mesh


static func cone(top: float, bottom: float, height: float, sides := 8) -> CylinderMesh:
	var mesh := CylinderMesh.new()
	mesh.top_radius = top
	mesh.bottom_radius = bottom
	mesh.height = height
	mesh.radial_segments = sides
	mesh.rings = 0
	return mesh


static func ball(radius: float, height: float, sides := 8, rings := 4) -> SphereMesh:
	var mesh := SphereMesh.new()
	mesh.radius = radius
	mesh.height = height
	mesh.radial_segments = sides
	mesh.rings = rings
	return mesh


## The material of everything with colors in its points.
static func paint(roughness := 0.95) -> StandardMaterial3D:
	var look := StandardMaterial3D.new()
	look.vertex_color_use_as_albedo = true
	look.vertex_color_is_srgb = true
	look.roughness = roughness
	return look


## A color that gives light. main.gd changes its strength with the time of day.
static func glow(color: Color, strength := 1.0) -> StandardMaterial3D:
	var look := StandardMaterial3D.new()
	look.albedo_color = color
	look.emission_enabled = true
	look.emission = color
	look.emission_energy_multiplier = strength
	look.roughness = 0.5
	return look
