class_name Island
extends BcTerrain
## The ground: an island with a mountain in the middle. The road makes its own way over it.

const SAND := Color(0.86, 0.76, 0.55)
const GRASS := Color(0.36, 0.5, 0.2)
const DRY := Color(0.6, 0.56, 0.3)
const ROCK := Color(0.47, 0.41, 0.37)

var _bumps := FastNoiseLite.new()


func _init() -> void:
	super()
	_bumps.seed = 4
	_bumps.frequency = 0.006
	_bumps.fractal_octaves = 4
	shape = _height


func _height(x: float, z: float) -> float:
	var place := Vector2(x, z)
	var bump := _bumps.get_noise_2d(x, z)
	# The coast goes in and out, and the sea is at 0.
	var coast := place.length() / (470.0 + 90.0 * _bumps.get_noise_2d(x * 0.35 + 900.0, z * 0.35))
	var y := lerpf(13.0 + bump * 16.0, -14.0, smoothstep(0.72, 1.12, coast))
	# The mountain, with ridges.
	var far := place.distance_to(Vector2(40, 110)) / 230.0
	if far < 1.0:
		y += pow(1.0 - far, 1.6) * (150.0 + 90.0 * absf(_bumps.get_noise_2d(x * 1.6, z * 1.6 + 300.0)))
	# The hills in the north, which the road has to climb.
	y += 34.0 * exp(-place.distance_squared_to(Vector2(0, -170)) / 20000.0)
	return y


func color_at(y: float, up: float) -> Color:
	var color := SAND.lerp(GRASS, smoothstep(2.2, 4.5, y)).lerp(DRY, smoothstep(35.0, 110.0, y))
	return color.lerp(ROCK, smoothstep(0.16, 0.34, 1.0 - up))
