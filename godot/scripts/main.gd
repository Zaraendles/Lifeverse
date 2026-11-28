extends Node3D
## LIFEVERSE Godot client: builds the 3D city from the Python simulation API,
## spawns citizen capsules, moves the player, syncs positions every 2 seconds,
## and drives the sun from the in-game clock (day/night cycle).

const API := "http://127.0.0.1:8900"
var http: HTTPRequest
var tick_http: HTTPRequest
var citizens := {}        # id -> MeshInstance3D
var vehicles := {}        # id -> MeshInstance3D
var player_node: MeshInstance3D
var player_id := -1
var sun: DirectionalLight3D
var timer := 0.0
var KIND_COLORS := {
	"house": Color(0.55, 0.43, 0.25), "apartment": Color(0.63, 0.55, 0.35),
	"hospital": Color(0.9, 0.35, 0.35), "school": Color(0.3, 0.55, 0.85),
	"office": Color(0.5, 0.5, 0.95), "market": Color(0.9, 0.65, 0.2),
	"cafe": Color(0.9, 0.5, 0.7), "factory": Color(0.55, 0.55, 0.55),
	"cityhall": Color(0.8, 0.8, 0.8), "park": Color(0.25, 0.62, 0.3),
}

func _ready() -> void:
	# Ground
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new(); plane.size = Vector2(500, 500)
	ground.mesh = plane
	var gm := StandardMaterial3D.new(); gm.albedo_color = Color(0.16, 0.3, 0.18)
	ground.material_override = gm
	ground.position = Vector3(250, 0, 250)
	add_child(ground)
	# Roads: asphalt strips on the street grid + dashed centre lines
	var road_mat := StandardMaterial3D.new(); road_mat.albedo_color = Color(0.12, 0.12, 0.14)
	var dash_mat := StandardMaterial3D.new(); dash_mat.albedo_color = Color(0.95, 0.85, 0.4)
	for st in [50.0, 150.0, 250.0, 350.0, 450.0]:
		for vertical in [true, false]:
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
	# Sun (day/night driven by API clock)
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	add_child(sun)
	var env := WorldEnvironment.new()
	var e := Environment.new(); e.background_mode = Environment.BG_SKY
	e.sky = Sky.new(); env.environment = e
	add_child(env)
	# Camera rig follows the player
	var cam := Camera3D.new(); cam.name = "Cam"; cam.position = Vector3(250, 160, 380)
	cam.look_at(Vector3(250, 0, 250)); add_child(cam)
	http = HTTPRequest.new(); add_child(http)
	http.request_completed.connect(_on_state)
	tick_http = HTTPRequest.new(); add_child(tick_http)
	_fetch()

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
	# Day/night: rotate sun + dim at night
	var hour: float = data["hour"]
	var day_factor: float = clamp(sin((hour - 6.0) / 12.0 * PI), 0.05, 1.0) if data["is_day"] else 0.05
	sun.light_energy = day_factor
	sun.rotation_degrees.x = -20 - 60 * ((hour - 6.0) / 12.0) if data["is_day"] else -120

func _window_texture() -> ImageTexture:
	# Procedural facade: dark walls + a grid of lit/unlit windows (shared by all buildings)
	var img := Image.create(64, 128, false, Image.FORMAT_RGB8)
	var rng := RandomNumberGenerator.new(); rng.seed = 99
	img.fill(Color(0.75, 0.75, 0.78))
	for wy in range(6, 124, 10):
		for wx in range(5, 58, 9):
			var lit := rng.randf() < 0.45
			img.fill_rect(Rect2i(wx, wy, 5, 6), Color(1.0, 0.85, 0.45) if lit else Color(0.25, 0.3, 0.4))
	return ImageTexture.create_from_image(img)

func _build_city(buildings: Array) -> void:
	var facade := _window_texture()
	for b in buildings:
		var h := float(b.get("height", 8.0))
		if b["kind"] == "park":
			var lawn := MeshInstance3D.new()
			var lm := BoxMesh.new(); lm.size = Vector3(46, 0.4, 46)
			lawn.mesh = lm
			var gm := StandardMaterial3D.new(); gm.albedo_color = Color(0.2, 0.55, 0.25)
			lawn.material_override = gm
			lawn.position = Vector3(b["x"], 0.2, b["y"])
			add_child(lawn)
			var rng := RandomNumberGenerator.new(); rng.seed = 1234
			for i in 26:  # trees
				var tree := MeshInstance3D.new()
				var sm := SphereMesh.new(); sm.radius = 2.2; sm.height = 4.4
				tree.mesh = sm
				var tm := StandardMaterial3D.new(); tm.albedo_color = Color(0.15, 0.45, 0.18)
				tree.material_override = tm
				tree.position = Vector3(b["x"] + rng.randf_range(-20, 20), 3.4, b["y"] + rng.randf_range(-20, 20))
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
			m.albedo_texture = facade
			m.uv1_scale = Vector3(1, max(1.0, h / 14.0), 1)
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
		var label := Label3D.new()
		label.text = b["name"]; label.position = Vector3(0, h / 2.0 + 2.5, 0)
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		box.add_child(label)

func _sync_vehicle(v: Dictionary) -> void:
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
		cabin.position = Vector3(0, 1.3, 0)
		node.add_child(cabin)
		add_child(node)
		vehicles[v["id"]] = node
	node.position = Vector3(v["x"], 1.2, v["y"])
	node.rotation.y = 0.0 if v["axis"] == "h" else PI / 2.0

func _sync_citizen(c: Dictionary) -> void:
	var node: MeshInstance3D
	if citizens.has(c["id"]):
		node = citizens[c["id"]]
	else:
		node = MeshInstance3D.new()
		var cap := CapsuleMesh.new(); cap.height = 3.4; cap.radius = 0.8
		node.mesh = cap
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(1, 0.85, 0.2) if c["is_player"] else Color.from_hsv(float(c["id"] % 12) / 12.0, 0.55, 0.9)
		node.material_override = m
		var label := Label3D.new()
		label.text = c["name"]; label.position = Vector3(0, 2.6, 0)
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		node.add_child(label)
		add_child(node)
		citizens[c["id"]] = node
		if c["is_player"]:
			player_node = node; player_id = int(c["id"])
	node.position = Vector3(c["x"], 1.7, c["y"])

func _process(delta: float) -> void:
	timer += delta
	# Player movement: WASD/arrows, sent to the simulation (server is source of truth)
	var dir := Vector3.ZERO
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP): dir.z -= 1
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN): dir.z += 1
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT): dir.x -= 1
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT): dir.x += 1
	if dir != Vector3.ZERO and player_node:
		player_node.position += dir.normalized() * 30.0 * delta
		var cam := $Cam as Camera3D
		cam.position = player_node.position + Vector3(0, 55, 65)
		cam.look_at(player_node.position)
	if timer >= 2.0:
		timer = 0.0
		if player_node:
			var req := HTTPRequest.new(); add_child(req)
			req.request_completed.connect(func(_a, _b, _c, _d): req.queue_free())
			var body := JSON.stringify({"dx": player_node.position.x - _server_player_pos().x,
										"dy": player_node.position.z - _server_player_pos().z})
			req.request(API + "/player/move", ["Content-Type: application/json"], HTTPClient.METHOD_POST, body)
		tick_http.request(API + "/tick?n=1", [], HTTPClient.METHOD_POST)
		_fetch()

func _server_player_pos() -> Vector3:
	return player_node.position  # local echo; server clamps to city bounds
