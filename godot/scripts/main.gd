extends Node3D
## LIFEVERSE Godot client v0.6 — "GTA View": TRUE street-level 3D.
## The city is built from the Python simulation API (same data as always),
## but the camera now lives INSIDE the city at eye level:
##   1 = WALK  — eye height 1.7 m, WASD + mouse look, walk the sidewalks
##   2 = DRIVE — chase camera behind a real sim car (E = next car)
##   3 = FLY   — free overview camera (the old vantage point, as fallback)
## Buildings get window facades that GLOW at night (separate emission
## texture), roads gain sidewalks, streetlights switch on after dark,
## cars carry headlights/taillights, citizens walk with a gentle bob,
## and the sun + sky follow the simulation clock.

const API := "http://127.0.0.1:8900"
const STREETS := [50.0, 150.0, 250.0, 350.0, 450.0]
var http: HTTPRequest
var tick_http: HTTPRequest
var citizens := {}        # id -> MeshInstance3D
var vehicles := {}        # id -> MeshInstance3D
var vehicle_data := {}    # id -> last API dictionary (axis/direction/active)
var bob_phase := {}       # citizen id -> float
var prev_pos := {}        # citizen id -> Vector3
var facade_mats: Array = []        # building materials (night emission)
var lamp_lights: Array = []        # OmniLight3D streetlights
var headlight_mat: StandardMaterial3D
var taillight_mat: StandardMaterial3D
var lamp_head_mat: StandardMaterial3D
var player_node: MeshInstance3D
var player_id := -1
var last_sent_pos := Vector3.ZERO
var have_sent_pos := false
var sun: DirectionalLight3D
var env: Environment
var cam: Camera3D
var hud: Label
var timer := 0.0
var mode := "walk"        # walk / drive / fly
var cam_yaw := 0.0        # Godot rotation.y of the camera (0 = facing -Z, north)
var cam_pitch := 0.0
var fly_pos := Vector3(250, 60, 330)
var drive_id := -1
var clock_text := ""
var night_f := 0.0        # 0 = full day, 1 = full night (from the sim clock)
var KIND_COLORS := {
	"house": Color(0.55, 0.43, 0.25), "apartment": Color(0.63, 0.55, 0.35),
	"hospital": Color(0.9, 0.35, 0.35), "school": Color(0.3, 0.55, 0.85),
	"office": Color(0.5, 0.5, 0.95), "market": Color(0.9, 0.65, 0.2),
	"cafe": Color(0.9, 0.5, 0.7), "factory": Color(0.55, 0.55, 0.55),
	"cityhall": Color(0.8, 0.8, 0.8), "park": Color(0.25, 0.62, 0.3),
}
var SIGN_TEXT := {"market": "MARKET", "cafe": "CAFE", "hospital": "HOSPITAL",
	"school": "SCHOOL", "office": "OFFICES", "factory": "FACTORY", "cityhall": "CITY HALL"}

func _ready() -> void:
	# Ground
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new(); plane.size = Vector2(500, 500)
	ground.mesh = plane
	var gm := StandardMaterial3D.new(); gm.albedo_color = Color(0.16, 0.3, 0.18)
	ground.material_override = gm
	ground.position = Vector3(250, 0, 250)
	add_child(ground)
	_build_roads_and_lights()
	# Sun + sky (both driven by the API clock in _on_state)
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	add_child(sun)
	env = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.45, 0.65, 0.9)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.7, 0.75, 0.85)
	env.ambient_light_energy = 0.6
	var we := WorldEnvironment.new(); we.environment = env
	add_child(we)
	# Camera (starts on a loading vantage, drops to eye level in WALK mode)
	cam = Camera3D.new(); cam.name = "Cam"
	cam.position = Vector3(250, 90, 420)
	cam.look_at(Vector3(250, 0, 250))
	add_child(cam)
	# HUD: mode + controls + sim clock, always on screen
	var layer := CanvasLayer.new(); add_child(layer)
	hud = Label.new()
	hud.position = Vector2(14, 10)
	hud.add_theme_font_size_override("font_size", 19)
	hud.add_theme_color_override("font_color", Color(1, 0.95, 0.75))
	hud.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.85))
	hud.add_theme_constant_override("shadow_offset_x", 1)
	hud.add_theme_constant_override("shadow_offset_y", 1)
	layer.add_child(hud)
	var cross := Label.new()
	cross.set_anchors_preset(Control.PRESET_FULL_RECT)
	cross.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	cross.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	cross.text = "+"
	cross.add_theme_font_size_override("font_size", 22)
	cross.add_theme_color_override("font_color", Color(1, 1, 1, 0.55))
	cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(cross)
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	http = HTTPRequest.new(); add_child(http)
	http.request_completed.connect(_on_state)
	tick_http = HTTPRequest.new(); add_child(tick_http)
	_fetch()

func _build_roads_and_lights() -> void:
	# Sidewalks (wide light slabs) under asphalt roads (narrower, raised)
	var walk_mat := StandardMaterial3D.new(); walk_mat.albedo_color = Color(0.62, 0.62, 0.64)
	var road_mat := StandardMaterial3D.new(); road_mat.albedo_color = Color(0.12, 0.12, 0.14)
	var dash_mat := StandardMaterial3D.new(); dash_mat.albedo_color = Color(0.95, 0.85, 0.4)
	for st in STREETS:
		for vertical in [true, false]:
			var walk := MeshInstance3D.new()
			var wm := BoxMesh.new()
			wm.size = Vector3(23, 0.12, 500) if vertical else Vector3(500, 0.12, 23)
			walk.mesh = wm; walk.material_override = walk_mat
			walk.position = Vector3(st, 0.06, 250) if vertical else Vector3(250, 0.06, st)
			add_child(walk)
			var road := MeshInstance3D.new()
			var rm := BoxMesh.new()
			rm.size = Vector3(16, 0.2, 500) if vertical else Vector3(500, 0.2, 16)
			road.mesh = rm; road.material_override = road_mat
			road.position = Vector3(st, 0.1, 250) if vertical else Vector3(250, 0.1, st)
			add_child(road)
			for d in range(10, 500, 24):
				var dash := MeshInstance3D.new()
				var dm := BoxMesh.new(); dm.size = Vector3(1.2, 0.26, 7) if vertical else Vector3(7, 0.26, 1.2)
				dash.mesh = dm; dash.material_override = dash_mat
				dash.position = Vector3(st, 0.12, d) if vertical else Vector3(d, 0.12, st)
				add_child(dash)
	# Streetlights: a pole + glowing head at every intersection and mid-block;
	# real OmniLights only at intersections (perf), all switch on at night.
	var pole_mat := StandardMaterial3D.new(); pole_mat.albedo_color = Color(0.2, 0.2, 0.22)
	lamp_head_mat = StandardMaterial3D.new()
	lamp_head_mat.albedo_color = Color(0.9, 0.9, 0.8)
	lamp_head_mat.emission_enabled = true
	lamp_head_mat.emission = Color(1.0, 0.88, 0.6)
	lamp_head_mat.emission_energy_multiplier = 0.0
	var spots: Array = []
	for sx in STREETS:
		for sz in STREETS:
			spots.append([sx + 10.6, sz + 10.6, true])
			spots.append([sx - 10.6, sz - 10.6, false])
	for st in STREETS:
		for t in [100.0, 200.0, 300.0, 400.0]:
			spots.append([st + 10.6, t, false])
			spots.append([t, st - 10.6, false])
	for s in spots:
		var pole := MeshInstance3D.new()
		var pm := CylinderMesh.new(); pm.top_radius = 0.16; pm.bottom_radius = 0.2; pm.height = 7.0
		pole.mesh = pm; pole.material_override = pole_mat
		pole.position = Vector3(s[0], 3.5, s[1])
		add_child(pole)
		var head := MeshInstance3D.new()
		var hm := SphereMesh.new(); hm.radius = 0.45; hm.height = 0.9
		head.mesh = hm; head.material_override = lamp_head_mat
		head.position = Vector3(s[0], 7.1, s[1])
		add_child(head)
		if s[2]:
			var omni := OmniLight3D.new()
			omni.position = Vector3(s[0], 6.8, s[1])
			omni.omni_range = 30.0
			omni.light_color = Color(1.0, 0.85, 0.6)
			omni.light_energy = 0.0
			add_child(omni)
			lamp_lights.append(omni)

func _fetch() -> void:
	http.request(API + "/state")

func _on_state(_r: int, code: int, _h: PackedStringArray, body: PackedByteArray) -> void:
	if code != 200:
		push_warning("LIFEVERSE API not reachable — start: uvicorn lifeverse.api:app --port 8900")
		return
	var data: Dictionary = JSON.parse_string(body.get_string_from_utf8())
	if citizens.is_empty():
		_build_city(data["buildings"])
	for c in data["citizens"]:
		_sync_citizen(c)
	for v in data.get("vehicles", []):
		_sync_vehicle(v)
	# Day/night from the sim clock: sun angle/energy, sky colour, night factor
	var hour: float = data["hour"]
	var is_day: bool = data["is_day"]
	var day_factor: float = clamp(sin((hour - 6.0) / 12.0 * PI), 0.05, 1.0) if is_day else 0.05
	night_f = 1.0 - clamp(day_factor, 0.0, 1.0)
	sun.light_energy = 0.12 + day_factor
	sun.light_color = Color(1.0, 0.75 + 0.25 * day_factor, 0.55 + 0.45 * day_factor)
	sun.rotation_degrees.x = -20 - 60 * ((hour - 6.0) / 12.0) if is_day else -120
	var sky_day := Color(0.45, 0.65, 0.9)
	var sky_dusk := Color(0.85, 0.5, 0.3)
	var sky_night := Color(0.02, 0.03, 0.07)
	var dusk_f: float = clamp(1.0 - abs(hour - 18.0) / 1.6, 0.0, 1.0)
	env.background_color = sky_night.lerp(sky_day, day_factor).lerp(sky_dusk, dusk_f * 0.55)
	env.ambient_light_energy = 0.22 + 0.45 * day_factor
	for m in facade_mats:
		m.emission_energy_multiplier = night_f * 1.7
	for l in lamp_lights:
		l.light_energy = night_f * 1.5
	lamp_head_mat.emission_energy_multiplier = night_f * 2.2
	if headlight_mat:
		headlight_mat.emission_energy_multiplier = 0.25 + night_f * 2.6
		taillight_mat.emission_energy_multiplier = 0.25 + night_f * 2.2
	clock_text = "Day %d · %02d:00 · %s · %s" % [int(data["day"]), int(hour), str(data["season"]), str(data["weather"])]

func _window_textures() -> Array:
	# One shared window layout -> [albedo facade, windows-only emission map].
	# Day: walls + glass. Night: the emission map makes the same windows glow.
	var layout: Array = []
	var rng := RandomNumberGenerator.new(); rng.seed = 99
	for wy in range(6, 124, 10):
		for wx in range(5, 58, 9):
			layout.append([wx, wy, rng.randf() < 0.45])
	var img := Image.create(64, 128, false, Image.FORMAT_RGB8)
	img.fill(Color(0.75, 0.75, 0.78))
	var emis := Image.create(64, 128, false, Image.FORMAT_RGB8)
	emis.fill(Color(0, 0, 0))
	for cell in layout:
		if cell[2]:
			img.fill_rect(Rect2i(cell[0], cell[1], 5, 6), Color(1.0, 0.85, 0.45))
			emis.fill_rect(Rect2i(cell[0], cell[1], 5, 6), Color(1.0, 0.8, 0.45))
		else:
			img.fill_rect(Rect2i(cell[0], cell[1], 5, 6), Color(0.25, 0.3, 0.4))
	return [ImageTexture.create_from_image(img), ImageTexture.create_from_image(emis)]

func _build_city(buildings: Array) -> void:
	var texs := _window_textures()
	for b in buildings:
		var h := float(b.get("height", 8.0))
		if b["kind"] == "park":
			var lawn := MeshInstance3D.new()
			var lm := BoxMesh.new(); lm.size = Vector3(46, 0.4, 46)
			lawn.mesh = lm
			var gm2 := StandardMaterial3D.new(); gm2.albedo_color = Color(0.2, 0.55, 0.25)
			lawn.material_override = gm2
			lawn.position = Vector3(b["x"], 0.2, b["y"])
			add_child(lawn)
			var rng := RandomNumberGenerator.new(); rng.seed = 1234
			var trunk_mat := StandardMaterial3D.new(); trunk_mat.albedo_color = Color(0.35, 0.25, 0.15)
			var leaf_mat := StandardMaterial3D.new(); leaf_mat.albedo_color = Color(0.15, 0.45, 0.18)
			for i in 26:  # trees: trunk + canopy
				var tx: float = b["x"] + rng.randf_range(-20, 20)
				var tz: float = b["y"] + rng.randf_range(-20, 20)
				var trunk := MeshInstance3D.new()
				var tm2 := CylinderMesh.new(); tm2.top_radius = 0.25; tm2.bottom_radius = 0.35; tm2.height = 3.4
				trunk.mesh = tm2; trunk.material_override = trunk_mat
				trunk.position = Vector3(tx, 1.7, tz)
				add_child(trunk)
				var tree := MeshInstance3D.new()
				var sm := SphereMesh.new(); sm.radius = 2.4; sm.height = 4.8
				tree.mesh = sm; tree.material_override = leaf_mat
				tree.position = Vector3(tx, 5.2, tz)
				add_child(tree)
			continue
		var box := MeshInstance3D.new()
		var mesh := BoxMesh.new()
		var wdt := 20.0 if b["kind"] in ["apartment", "office", "hospital"] else 14.0
		mesh.size = Vector3(wdt, h, wdt)
		box.mesh = mesh
		var m := StandardMaterial3D.new()
		m.albedo_color = KIND_COLORS.get(b["kind"], Color.WHITE)
		if h >= 12.0:
			m.albedo_texture = texs[0]
			m.uv1_scale = Vector3(1, max(1.0, h / 14.0), 1)
			m.emission_enabled = true
			m.emission = Color(1.0, 0.82, 0.5)
			m.emission_texture = texs[1]
			m.emission_energy_multiplier = night_f * 1.7
			facade_mats.append(m)
		box.material_override = m
		box.position = Vector3(b["x"], h / 2.0, b["y"])
		add_child(box)
		var roof := MeshInstance3D.new()
		var rm2 := BoxMesh.new(); rm2.size = Vector3(wdt + 1.5, 0.8, wdt + 1.5)
		roof.mesh = rm2
		var rmat := StandardMaterial3D.new(); rmat.albedo_color = Color(0.3, 0.28, 0.3)
		roof.material_override = rmat
		roof.position = Vector3(0, h / 2.0 + 0.4, 0)
		box.add_child(roof)
		if h >= 20.0:  # rooftop AC unit on the towers
			var ac := MeshInstance3D.new()
			var am := BoxMesh.new(); am.size = Vector3(3.5, 1.6, 2.6)
			ac.mesh = am; ac.material_override = rmat
			ac.position = Vector3(wdt * 0.22, h / 2.0 + 1.5, -wdt * 0.18)
			box.add_child(ac)
		var label := Label3D.new()
		label.text = b["name"]; label.position = Vector3(0, h / 2.0 + 2.5, 0)
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		box.add_child(label)
		if SIGN_TEXT.has(b["kind"]):
			_add_sign(box, b, wdt)

func _add_sign(box: MeshInstance3D, b: Dictionary, wdt: float) -> void:
	# Ground-floor shop sign on the wall that faces the nearest street
	var best_axis := 0  # 0 = faces +/-x, 1 = faces +/-z
	var best_d := 1e9
	var sign_dir := 1.0
	for s in STREETS:
		if abs(b["x"] - s) < best_d:
			best_d = abs(b["x"] - s); best_axis = 0; sign_dir = sign(b["x"] - s)
	for s in STREETS:
		if abs(b["y"] - s) < best_d:
			best_d = abs(b["y"] - s); best_axis = 1; sign_dir = sign(b["y"] - s)
	var sign_label := Label3D.new()
	sign_label.text = SIGN_TEXT[b["kind"]]
	sign_label.font_size = 72
	sign_label.pixel_size = 0.02
	sign_label.modulate = Color(1.0, 0.85, 0.35)
	sign_label.outline_size = 10
	if best_axis == 0:
		sign_label.position = Vector3(sign_dir * (wdt / 2.0 + 0.35), -float(b.get("height", 8.0)) / 2.0 + 4.4, 0)
		sign_label.rotation.y = PI / 2.0 if sign_dir > 0 else -PI / 2.0
	else:
		sign_label.position = Vector3(0, -float(b.get("height", 8.0)) / 2.0 + 4.4, sign_dir * (wdt / 2.0 + 0.35))
		sign_label.rotation.y = 0.0 if sign_dir > 0 else PI
	box.add_child(sign_label)

func _light_materials() -> void:
	if headlight_mat:
		return
	headlight_mat = StandardMaterial3D.new()
	headlight_mat.albedo_color = Color(0.95, 0.92, 0.8)
	headlight_mat.emission_enabled = true
	headlight_mat.emission = Color(1.0, 0.95, 0.75)
	headlight_mat.emission_energy_multiplier = 0.25
	taillight_mat = StandardMaterial3D.new()
	taillight_mat.albedo_color = Color(0.6, 0.1, 0.1)
	taillight_mat.emission_enabled = true
	taillight_mat.emission = Color(1.0, 0.15, 0.1)
	taillight_mat.emission_energy_multiplier = 0.25

func _sync_vehicle(v: Dictionary) -> void:
	_light_materials()
	vehicle_data[v["id"]] = v
	var node: MeshInstance3D
	if vehicles.has(v["id"]):
		node = vehicles[v["id"]]
	else:
		node = MeshInstance3D.new()
		var body := BoxMesh.new()
		var long := 9.0 if v["kind"] in ["bus", "truck"] else 5.5
		body.size = Vector3(long, 1.8 if v["kind"] != "bus" else 2.6, 2.6)
		node.mesh = body
		var m := StandardMaterial3D.new()
		m.albedo_color = Color.html(v.get("color", "#c0392b"))
		node.material_override = m
		var cabin := MeshInstance3D.new()
		var cm := BoxMesh.new(); cm.size = Vector3(long * 0.45, 1.0, 2.2)
		cabin.mesh = cm
		var cmat := StandardMaterial3D.new(); cmat.albedo_color = Color(0.15, 0.2, 0.3)
		cabin.material_override = cmat
		cabin.position = Vector3(-long * 0.06, 1.3, 0)
		node.add_child(cabin)
		for sx in [1.0, -1.0]:  # headlights (+x = front) and taillights (-x)
			for sz in [-0.8, 0.8]:
				var lamp := MeshInstance3D.new()
				var lm2 := SphereMesh.new(); lm2.radius = 0.26; lm2.height = 0.52
				lamp.mesh = lm2
				lamp.material_override = headlight_mat if sx > 0 else taillight_mat
				lamp.position = Vector3(sx * (long / 2.0 + 0.08), -0.25, sz)
				node.add_child(lamp)
		add_child(node)
		vehicles[v["id"]] = node
	node.position = Vector3(v["x"], 1.15, v["y"])
	# Heading: mesh length runs along +x, front is +x
	if v["axis"] == "h":
		node.rotation.y = 0.0 if int(v["direction"]) > 0 else PI
	else:
		node.rotation.y = -PI / 2.0 if int(v["direction"]) > 0 else PI / 2.0
	node.visible = bool(v.get("active", true))

func _sync_citizen(c: Dictionary) -> void:
	var node: MeshInstance3D
	if citizens.has(c["id"]):
		node = citizens[c["id"]]
	else:
		node = MeshInstance3D.new()
		var cap := CapsuleMesh.new(); cap.height = 1.8; cap.radius = 0.35
		node.mesh = cap
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(1, 0.85, 0.2) if c["is_player"] else Color.from_hsv(float(c["id"] % 12) / 12.0, 0.55, 0.9)
		node.material_override = m
		var head := MeshInstance3D.new()
		var hm := SphereMesh.new(); hm.radius = 0.27; hm.height = 0.54
		head.mesh = hm
		var hmat := StandardMaterial3D.new(); hmat.albedo_color = Color(0.93, 0.78, 0.62)
		head.material_override = hmat
		head.position = Vector3(0, 0.82, 0)
		node.add_child(head)
		var label := Label3D.new()
		label.text = c["name"]; label.position = Vector3(0, 1.45, 0)
		label.font_size = 40; label.pixel_size = 0.008
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		node.add_child(label)
		add_child(node)
		citizens[c["id"]] = node
		bob_phase[c["id"]] = 0.0
		prev_pos[c["id"]] = Vector3(c["x"], 0.9, c["y"])
		if c["is_player"]:
			player_node = node; player_id = int(c["id"])
	node.position = Vector3(c["x"], 0.9, c["y"])

func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and mode != "drive":
		cam_yaw -= event.relative.x * 0.0032
		cam_pitch = clamp(cam_pitch - event.relative.y * 0.0032, -1.25, 1.25)
	if event is InputEventMouseButton and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_1:
				mode = "walk"
			KEY_2:
				mode = "drive"; _pick_drive_target()
			KEY_3:
				mode = "fly"; fly_pos = cam.position
			KEY_E:
				if mode == "drive":
					_cycle_drive_target()
			KEY_ESCAPE:
				Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func _active_vehicle_ids() -> Array:
	var ids: Array = []
	for id in vehicle_data.keys():
		if bool(vehicle_data[id].get("active", true)):
			ids.append(id)
	ids.sort()
	return ids

func _pick_drive_target() -> void:
	var ids := _active_vehicle_ids()
	if ids.is_empty():
		drive_id = -1
		return
	var best = ids[0]
	var best_d := 1e18
	for id in ids:
		var n: MeshInstance3D = vehicles[id]
		var dd: float = n.position.distance_squared_to(cam.position)
		if dd < best_d:
			best_d = dd; best = id
	drive_id = best

func _cycle_drive_target() -> void:
	var ids := _active_vehicle_ids()
	if ids.is_empty():
		drive_id = -1
		return
	var idx := ids.find(drive_id)
	drive_id = ids[(idx + 1) % ids.size()]

func _forward() -> Vector3:
	return Vector3(-sin(cam_yaw), 0, -cos(cam_yaw))

func _right() -> Vector3:
	return Vector3(cos(cam_yaw), 0, -sin(cam_yaw))

func _update_camera(delta: float) -> void:
	var fast := 1.0
	if mode == "walk":
		if player_node:
			var dir := Vector3.ZERO
			if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP): dir += _forward()
			if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN): dir -= _forward()
			if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT): dir -= _right()
			if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT): dir += _right()
			fast = 2.1 if Input.is_key_pressed(KEY_SHIFT) else 1.0
			if dir != Vector3.ZERO:
				player_node.position += dir.normalized() * 13.0 * fast * delta
				player_node.position.x = clamp(player_node.position.x, 4.0, 496.0)
				player_node.position.z = clamp(player_node.position.z, 4.0, 496.0)
			cam.position = player_node.position + Vector3(0, 0.75, 0)  # eye ~1.65 m
			cam.rotation = Vector3(cam_pitch, cam_yaw, 0)
	elif mode == "drive":
		if drive_id == -1 or not vehicles.has(drive_id) or not bool(vehicle_data[drive_id].get("active", true)):
			_pick_drive_target()
		if drive_id != -1 and vehicles.has(drive_id):
			var car: MeshInstance3D = vehicles[drive_id]
			var vd: Dictionary = vehicle_data[drive_id]
			var heading := Vector3(float(int(vd["direction"])), 0, 0) if vd["axis"] == "h" else Vector3(0, 0, float(int(vd["direction"])))
			var desired: Vector3 = car.position - heading * 11.5 + Vector3(0, 4.6, 0)
			cam.position = cam.position.lerp(desired, min(1.0, 3.2 * delta))
			cam.look_at(car.position + heading * 13.0 + Vector3(0, 1.2, 0), Vector3.UP)
			if player_node:  # you ride along: the sim player travels with the car
				player_node.position = Vector3(car.position.x, 0.9, car.position.z)
	elif mode == "fly":
		var dir := Vector3.ZERO
		var f3 := Vector3(-sin(cam_yaw) * cos(cam_pitch), sin(cam_pitch), -cos(cam_yaw) * cos(cam_pitch))
		if Input.is_key_pressed(KEY_W): dir += f3
		if Input.is_key_pressed(KEY_S): dir -= f3
		if Input.is_key_pressed(KEY_A): dir -= _right()
		if Input.is_key_pressed(KEY_D): dir += _right()
		if Input.is_key_pressed(KEY_E): dir += Vector3.UP
		if Input.is_key_pressed(KEY_Q): dir -= Vector3.UP
		fast = 2.4 if Input.is_key_pressed(KEY_SHIFT) else 1.0
		if dir != Vector3.ZERO:
			fly_pos += dir.normalized() * 55.0 * fast * delta
			fly_pos.x = clamp(fly_pos.x, -60.0, 560.0)
			fly_pos.z = clamp(fly_pos.z, -60.0, 560.0)
			fly_pos.y = clamp(fly_pos.y, 1.2, 320.0)
		cam.position = fly_pos
		cam.rotation = Vector3(cam_pitch, cam_yaw, 0)
	hud.text = "LIFEVERSE — GTA VIEW · %s\nMode: %s    [1] Walk  [2] Drive (E = next car)  [3] Fly\nWalk/Fly: WASD + mouse look · Shift = fast · Esc = mouse" % [
		clock_text, mode.to_upper()]

func _process(delta: float) -> void:
	timer += delta
	_update_camera(delta)
	# Citizens bob gently while they move (walk cycle feel at street level)
	for id in citizens.keys():
		var n: MeshInstance3D = citizens[id]
		var moved := 0.0
		if prev_pos.has(id):
			var pp: Vector3 = prev_pos[id]
			moved = Vector2(n.position.x - pp.x, n.position.z - pp.z).length()
		if moved > 0.02:
			bob_phase[id] = float(bob_phase[id]) + delta * 9.0
			n.position.y = 0.9 + abs(sin(float(bob_phase[id]) + float(id))) * 0.07
		else:
			n.position.y = 0.9
		prev_pos[id] = n.position
	if timer >= 2.0:
		timer = 0.0
		if player_node:
			if not have_sent_pos:
				last_sent_pos = player_node.position
				have_sent_pos = true
			var req := HTTPRequest.new(); add_child(req)
			req.request_completed.connect(func(_a, _b, _c, _d): req.queue_free())
			var body := JSON.stringify({"dx": player_node.position.x - last_sent_pos.x,
										"dy": player_node.position.z - last_sent_pos.z})
			last_sent_pos = player_node.position
			req.request(API + "/player/move", ["Content-Type: application/json"], HTTPClient.METHOD_POST, body)
		tick_http.request(API + "/tick?n=1", [], HTTPClient.METHOD_POST)
		_fetch()
