import base64
import subprocess
import sys
from pathlib import Path

import cv2
import nbtlib
import numpy as np
import pytest

import app as web
from builder.build_house import build_house


def plan(**changes):
    return {"width": 12, "depth": 8, "height": 4, "walls": [], "doors": [], **changes}


def read_schem(path):
    root = nbtlib.load(path)
    assert int(root["Version"]) == 2
    assert int(root["DataVersion"]) == 3465
    w, h, d = (int(root[key]) for key in ("Width", "Height", "Length"))
    palette = {int(index): str(state) for state, index in root["Palette"].items()}
    data = bytes(int(byte) & 255 for byte in root["BlockData"])
    # The test houses have fewer than 128 palette entries, so each VarInt is one byte.
    assert max(palette) < 128
    assert len(data) == w * h * d
    return (w, h, d), {
        (x, y, z): palette[data[x + z * w + y * w * d]]
        for y in range(h) for z in range(d) for x in range(w)
    }


@pytest.mark.parametrize("x,z,facing", [
    (4, 0, "north"), (6, 7, "south"), (0, 3, "west"), (11, 4, "east"),
    (4, 0, "south"),
])
def test_schematic_places_both_door_halves_on_wall(tmp_path, x, z, facing):
    path = build_house(plan(doors=[{"x": x, "z": z, "facing": facing}]), str(tmp_path))
    size, blocks = read_schem(path)
    assert size == (12, 6, 8)
    for y, half in [(1, "lower"), (2, "upper")]:
        assert blocks[x, y, z] == (
            f"minecraft:oak_door[facing={facing},half={half},hinge=left,open=false,powered=false]"
        )
    assert blocks[x, 0, z] == "minecraft:stone_bricks"
    assert blocks[x, 3, z] == "minecraft:oak_planks"
    assert blocks[0, 1, 0] == "minecraft:oak_log"
    assert blocks[1, 0, 1] == "minecraft:stone_bricks"
    assert blocks[1, 1, 1] == "minecraft:air"
    assert blocks[1, 5, 1] == "minecraft:oak_slab[type=bottom]"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "OUT_DIR", str(tmp_path))
    return web.app.test_client()


def test_edited_plan_matches_preview_and_download(client, tmp_path):
    original = plan(doors=[{"x": 5, "z": 0, "facing": "north"}])
    edited = plan(width=9, depth=6, height=2, doors=[
        {"x": 8, "z": 3, "facing": "east"},
        {"x": 2, "z": 5, "facing": "south"},
    ])
    assert client.post("/api/preview", json=original).json["plan"] == original
    preview = client.post("/api/preview", json=edited)
    assert preview.status_code == 200
    assert preview.json["plan"] == edited
    raw = base64.b64decode(preview.json["top"].split(",", 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert tuple(pixels[3 * 24 + 6, 8 * 24 + 12]) == (40, 60, 200)
    assert tuple(pixels[3 * 24 + 12, 8 * 24 + 20]) == (255, 255, 255)
    assert tuple(pixels[12, 5 * 24 + 12]) == (60, 110, 160)
    assert not list(tmp_path.iterdir())
    generated = client.post("/api/generate", json=edited)
    assert generated.status_code == 200
    url = generated.json["files"]["schem"]
    assert client.get(url).status_code == 200
    size, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert size == (9, 4, 6)
    assert "facing=east,half=lower" in blocks[8, 1, 3]
    assert "facing=south,half=upper" in blocks[2, 2, 5]
    assert blocks[5, 1, 0] == "minecraft:oak_planks"
    assert {pos: state for pos, state in blocks.items() if state != "minecraft:air"} == {
        (x, y, z): state for x, y, z, state in preview.json["blocks"]
    }


@pytest.mark.parametrize("changes,message", [
    ({"width": True}, "가로"),
    ({"depth": 65}, "세로"),
    ({"height": 1}, "높이"),
    ({"doors": [{"x": 0, "z": 0, "facing": "north"}]}, "모서리"),
    ({"doors": [{"x": 2, "z": 2, "facing": "north"}]}, "외벽"),
    ({"doors": [{"x": 2, "z": 0, "facing": "east"}]}, "방향"),
    ({"doors": [{"x": 12, "z": 0, "facing": "north"}]}, "범위"),
    ({"doors": [{"x": 2, "z": 0, "facing": "north"}] * 2}, "중복"),
    ({"walls": [{"x1": 0, "z1": 2, "x2": 11, "z2": 2}]}, "외벽"),
])
def test_invalid_plan_rejected_for_preview_and_generation(client, tmp_path, changes, message):
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=plan(**changes))
        assert response.status_code == 422
        assert message in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_full_rectangle_accepts_reversed_wall_endpoints(tmp_path):
    path = build_house(plan(walls=[
        {"x1": 11, "z1": 0, "x2": 0, "z2": 0},
        {"x1": 0, "z1": 7, "x2": 11, "z2": 7},
        {"x1": 0, "z1": 7, "x2": 0, "z2": 0},
        {"x1": 11, "z1": 0, "x2": 11, "z2": 7},
    ]), str(tmp_path))
    _, blocks = read_schem(path)
    assert blocks[11, 4, 3] == "minecraft:oak_planks"
    assert blocks[10, 4, 3] == "minecraft:air"


def test_analysis_warns_and_still_allows_correction_when_ocr_misses(client, tmp_path, monkeypatch):
    monkeypatch.setattr("pipeline.run.run_ocr", lambda image: [])
    with open("samples/plan_12x8.png", "rb") as sample:
        result = client.post("/api/analyze", data={"image": (sample, "plan.png")})
    assert result.status_code == 200
    assert any("치수" in warning for warning in result.json["warnings"])
    assert result.json["plan"]["doors"]
    assert client.get(result.json["files"]["debug"]).status_code == 200
    assert not list(tmp_path.glob("*.schem"))


def test_analysis_rejects_image_without_walls(client, tmp_path, monkeypatch):
    monkeypatch.setattr("pipeline.run.run_ocr", lambda image: [])
    blank = tmp_path / "blank.png"
    image = cv2.imread("samples/plan_12x8.png")
    image[:] = 255
    cv2.imwrite(str(blank), image)
    with blank.open("rb") as sample:
        result = client.post("/api/analyze", data={"image": (sample, blank.name)})
    assert result.status_code == 422
    assert "벽을 찾지 못했습니다" in result.json["error"]
    assert not list(tmp_path.glob("*.schem"))


def test_builder_can_still_run_as_a_script(tmp_path):
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "builder/build_house.py"), str(root / "samples/floorplan_12x8.json")],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert read_schem(tmp_path / "output" / "house.schem")[0] == (12, 6, 8)


def test_legacy_convert_still_generates_schematic(client, tmp_path, monkeypatch):
    monkeypatch.setattr("pipeline.run.run_ocr", lambda image: [
        {"text": "12", "value": 12, "bbox": [350, 40, 420, 85], "conf": 0.99},
    ])
    with open("samples/plan_12x8.png", "rb") as sample:
        response = client.post("/api/convert", data={"image": (sample, "plan.png"), "height": "5"})
    assert response.status_code == 200
    result = response.json
    assert result["plan"]["height"] == 5
    assert result["plan"]["width"] == 12
    assert result["blocks"]
    for url in result["files"].values():
        assert client.get(url).status_code == 200


def test_selected_materials_match_preview_counts_and_schematic(client, tmp_path):
    request_plan = plan(doors=[{"x": 5, "z": 0, "facing": "north"}], materials={
        "floor": "birch_planks",
        "wall": "bricks",
        "corner": "spruce_log",
        "roof": "stone_brick_slab",
        "door": "spruce_door",
    })
    preview = client.post("/api/preview", json=request_plan)
    assert preview.status_code == 200
    assert preview.json["material_counts"] == {
        "birch_planks": 96, "bricks": 126, "spruce_log": 16, "stone_brick_slab": 96, "spruce_door": 1,
    }
    generated = client.post("/api/generate", json=preview.json["plan"])
    url = generated.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert blocks[3, 0, 2] == "minecraft:birch_planks"
    assert blocks[4, 2, 0] == "minecraft:bricks"
    assert blocks[0, 1, 0] == "minecraft:spruce_log"
    assert blocks[3, 5, 2] == "minecraft:stone_brick_slab[type=bottom]"
    assert blocks[5, 1, 0].startswith("minecraft:spruce_door[facing=north,half=lower,")
    assert blocks[5, 2, 0].startswith("minecraft:spruce_door[facing=north,half=upper,")
    assert {(x, y, z): state for x, y, z, state in preview.json["blocks"]} == {
        position: state for position, state in blocks.items() if state != "minecraft:air"
    }


@pytest.mark.parametrize("materials", [
    {"door": "iron_door"}, {"wall": "spruce_door"}, {"roof": "missing_slab"},
    {"floor": ["birch_planks"]}, {"extra": "stone_bricks"}, None,
])
def test_unavailable_materials_rejected(client, tmp_path, materials):
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=plan(materials=materials))
        assert response.status_code == 422
        assert "재료" in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_window_replaces_only_the_second_wall_block_and_appears_on_map(client, tmp_path):
    edited = plan(windows=[{"x": 4, "z": 0}, {"x": 11, "z": 3}])
    preview = client.post("/api/preview", json=edited)
    assert preview.status_code == 200
    assert preview.json["material_counts"]["glass"] == 2
    raw = base64.b64decode(preview.json["top"].split(",", 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert tuple(pixels[12, 4 * 24 + 12]) == (225, 150, 50)

    response = client.post("/api/generate", json=preview.json["plan"])
    assert response.status_code == 200
    url = response.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert blocks[4, 1, 0] == "minecraft:oak_planks"
    assert blocks[4, 2, 0] == "minecraft:glass"
    assert blocks[4, 3, 0] == "minecraft:oak_planks"
    assert blocks[11, 2, 3] == "minecraft:glass"
    assert [(x, y, z) for x, y, z, state in preview.json["blocks"] if state == "minecraft:glass"] == [
        (4, 2, 0), (11, 2, 3),
    ]


@pytest.mark.parametrize("changes,text", [
    ({"windows": {"x": 3, "z": 0}}, "목록"),
    ({"windows": [{"x": 0, "z": 0}]}, "모서리"),
    ({"windows": [{"x": 3, "z": 1}]}, "외벽"),
    ({"windows": [{"x": 12, "z": 0}]}, "범위"),
    ({"windows": [{"x": 3, "z": 0}] * 2}, "중복"),
    ({"windows": [{"x": 3, "z": 0}], "doors": [{"x": 3, "z": 0, "facing": "north"}]}, "중복"),
    ({"windows": [{"x": 3, "z": 0}], "height": 2}, "높이"),
])
def test_invalid_windows_rejected(client, tmp_path, changes, text):
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=plan(**changes))
        assert response.status_code == 422
        assert text in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_wide_windows_follow_each_wall_and_are_saved(client, tmp_path):
    wide = plan(windows=[
        {"x": 2, "z": 0, "width": 3},
        {"x": 6, "z": 7, "width": 2},
        {"x": 0, "z": 2, "width": 3},
        {"x": 11, "z": 4, "width": 2},
    ])
    expected = {
        (2, 2, 0), (3, 2, 0), (4, 2, 0),
        (6, 2, 7), (7, 2, 7),
        (0, 2, 2), (0, 2, 3), (0, 2, 4),
        (11, 2, 4), (11, 2, 5),
    }
    preview = client.post("/api/preview", json=wide)
    assert preview.status_code == 200
    assert preview.json["material_counts"]["glass"] == 10
    assert {(x, y, z) for x, y, z, state in preview.json["blocks"] if state == "minecraft:glass"} == expected
    raw = base64.b64decode(preview.json["top"].split(",", 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert all(tuple(pixels[z * 24 + 12, x * 24 + 12]) == (225, 150, 50) for x, _, z in expected)
    response = client.post("/api/generate", json=preview.json["plan"])
    assert response.status_code == 200
    url = response.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert {position for position, block in blocks.items() if block == "minecraft:glass"} == expected


@pytest.mark.parametrize("windows,doors,text", [
    ([{"x": 8, "z": 0, "width": 4}], [], "모서리"),
    ([{"x": 11, "z": 5, "width": 3}], [], "모서리"),
    ([{"x": 3, "z": 0, "width": 0}], [], "너비"),
    ([{"x": 3, "z": 0, "width": True}], [], "너비"),
    ([{"x": 3, "z": 0, "width": 2.5}], [], "너비"),
    ([{"x": 3, "z": 0, "width": 4}], [{"x": 6, "z": 0, "facing": "north"}], "중복"),
    ([{"x": 3, "z": 0, "width": 4}, {"x": 1, "z": 0, "width": 3}], [], "중복"),
])
def test_invalid_wide_windows_rejected(client, tmp_path, windows, doors, text):
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=plan(windows=windows, doors=doors))
        assert response.status_code == 422
        assert text in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_window_height_matches_preview_material_count_and_schematic(client, tmp_path):
    tall = plan(height=6, windows=[
        {"x": 2, "z": 0, "width": 3, "height": 4},
        {"x": 11, "z": 2, "height": 2},
        {"x": 6, "z": 7},
    ])
    expected = {(x, y, 0) for x in (2, 3, 4) for y in (2, 3, 4, 5)}
    expected.update({(11, 2, 2), (11, 3, 2), (6, 2, 7)})
    preview = client.post("/api/preview", json=tall)
    assert preview.status_code == 200
    assert preview.json["material_counts"]["glass"] == 15
    assert {(x, y, z) for x, y, z, state in preview.json["blocks"] if state == "minecraft:glass"} == expected

    response = client.post("/api/generate", json=preview.json["plan"])
    assert response.status_code == 200
    url = response.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert {position for position, block in blocks.items() if block == "minecraft:glass"} == expected
    for x in (2, 3, 4):
        assert blocks[x, 1, 0] == "minecraft:oak_planks"
        assert blocks[x, 6, 0] == "minecraft:oak_planks"


@pytest.mark.parametrize("height", [0, 3, -1, True, 1.5, None])
def test_invalid_window_height_is_rejected(client, tmp_path, height):
    tall = plan(windows=[{"x": 4, "z": 0, "height": height}])
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=tall)
        assert response.status_code == 422
        assert "창문 1의 높이" in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_window_bottom_moves_glass_without_changing_size_or_plan_marker(client, tmp_path):
    edited = plan(height=6, windows=[
        {"x": 2, "z": 0, "width": 2, "height": 2, "bottom_y": 4},
        {"x": 0, "z": 2, "height": 2, "bottom_y": 1},
        {"x": 6, "z": 7},
    ])
    expected = {(2, 4, 0), (2, 5, 0), (3, 4, 0), (3, 5, 0), (0, 1, 2), (0, 2, 2), (6, 2, 7)}
    preview = client.post("/api/preview", json=edited)
    assert preview.status_code == 200
    assert preview.json["material_counts"]["glass"] == len(expected)
    assert {(x, y, z) for x, y, z, state in preview.json["blocks"] if state == "minecraft:glass"} == expected
    raw = base64.b64decode(preview.json["top"].split(",", 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    for x, _, z in expected:
        assert tuple(pixels[z * 24 + 12, x * 24 + 12]) == (225, 150, 50)

    response = client.post("/api/generate", json=preview.json["plan"])
    assert response.status_code == 200
    url = response.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert {position for position, block in blocks.items() if block == "minecraft:glass"} == expected
    assert blocks[0, 0, 2] == "minecraft:stone_bricks"
    assert blocks[2, 3, 0] == "minecraft:oak_planks"
    assert blocks[2, 6, 0] == "minecraft:oak_planks"


@pytest.mark.parametrize("bottom_y,height,error", [
    (0, 1, "시작 높이"), (4, 1, "시작 높이"),
    (True, 1, "시작 높이"), (1.5, 1, "시작 높이"), (None, 1, "시작 높이"),
    (3, 2, "높이는 1~1"),
])
def test_invalid_window_bottom_is_rejected(client, tmp_path, bottom_y, height, error):
    edited = plan(windows=[{"x": 4, "z": 0, "height": height, "bottom_y": bottom_y}])
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=edited)
        assert response.status_code == 422
        assert error in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_window_glass_selection_matches_preview_counts_and_schematic(client, tmp_path):
    edited = plan(windows=[
        {"x": 2, "z": 0, "width": 2, "height": 2, "glass": "cyan_stained_glass"},
        {"x": 6, "z": 7, "bottom_y": 1, "glass": "tinted_glass"},
        {"x": 11, "z": 2},
    ])
    expected = {
        (2, 2, 0): "minecraft:cyan_stained_glass", (2, 3, 0): "minecraft:cyan_stained_glass",
        (3, 2, 0): "minecraft:cyan_stained_glass", (3, 3, 0): "minecraft:cyan_stained_glass",
        (6, 1, 7): "minecraft:tinted_glass",
        (11, 2, 2): "minecraft:glass",
    }
    preview = client.post("/api/preview", json=edited)
    assert preview.status_code == 200
    counts = preview.json["material_counts"]
    assert {block: count for block, count in counts.items() if block.endswith("glass")} == {
        "cyan_stained_glass": 4, "tinted_glass": 1, "glass": 1,
    }
    assert {(x, y, z): state for x, y, z, state in preview.json["blocks"] if state.endswith("glass")} == expected
    raw = base64.b64decode(preview.json["top"].split(",", 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    for x, _, z in expected:
        assert tuple(pixels[z * 24 + 12, x * 24 + 12]) == (225, 150, 50)

    response = client.post("/api/generate", json=preview.json["plan"])
    assert response.status_code == 200
    url = response.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert {position: state for position, state in blocks.items() if state.endswith("glass")} == expected


@pytest.mark.parametrize("glass", ["dirt", "tinted_glass_pane", "missing_glass", ["tinted_glass"], None])
def test_invalid_window_glass_rejected(client, tmp_path, glass):
    edited = plan(windows=[{"x": 4, "z": 0, "glass": glass}])
    for route in ("/api/preview", "/api/generate"):
        response = client.post(route, json=edited)
        assert response.status_code == 422
        assert "창문 1의 유리" in response.json["error"]
    assert not list(tmp_path.iterdir())


def test_clear_and_stained_panes_match_preview_and_schematic(client, tmp_path):
    edited = plan(
        doors=[{"x": 5, "z": 0, "facing": "north"}],
        windows=[
            {"x": 3, "z": 0, "width": 2, "height": 2, "glass": "glass_pane"},
            {"x": 11, "z": 3, "width": 2, "glass": "cyan_stained_glass_pane"},
            {"x": 11, "z": 5, "glass": "glass_pane"},
            {"x": 7, "z": 7, "glass": "red_stained_glass"},
        ],
    )
    west_east = "[east=true,north=false,south=false,waterlogged=false,west=true]"
    west_only = "[east=false,north=false,south=false,waterlogged=false,west=true]"
    north_south = "[east=false,north=true,south=true,waterlogged=false,west=false]"
    expected = {
        (3, 2, 0): "minecraft:glass_pane" + west_east,
        (3, 3, 0): "minecraft:glass_pane" + west_east,
        (4, 2, 0): "minecraft:glass_pane" + west_only,
        (4, 3, 0): "minecraft:glass_pane" + west_east,
        (11, 2, 3): "minecraft:cyan_stained_glass_pane" + north_south,
        (11, 2, 4): "minecraft:cyan_stained_glass_pane" + north_south,
        (11, 2, 5): "minecraft:glass_pane" + north_south,
        (7, 2, 7): "minecraft:red_stained_glass",
    }
    preview = client.post("/api/preview", json=edited)
    assert preview.status_code == 200
    counts = preview.json["material_counts"]
    assert counts["glass_pane"] == 5
    assert counts["cyan_stained_glass_pane"] == 2
    assert counts["red_stained_glass"] == 1
    states = {(x, y, z): state for x, y, z, state in preview.json["blocks"]}
    assert {position: states[position] for position in expected} == expected
    raw = base64.b64decode(preview.json["top"].split(",", 1)[1])
    pixels = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    for x, _, z in expected:
        assert tuple(pixels[z * 24 + 12, x * 24 + 12]) == (225, 150, 50)

    response = client.post("/api/generate", json=preview.json["plan"])
    assert response.status_code == 200
    url = response.json["files"]["schem"]
    _, blocks = read_schem(tmp_path / url.rsplit("/", 1)[-1])
    assert {position: blocks[position] for position in expected} == expected


@pytest.mark.parametrize("roof_type", ["flat", "gable", "none"])
def test_roof_preview_matches_download(client, tmp_path, roof_type):
    edited = plan(roof_type=roof_type, doors=[{"x": 5, "z": 0, "facing": "north"}])
    preview = client.post("/api/preview", json=edited)
    generated = client.post("/api/generate", json=edited)
    assert preview.status_code == generated.status_code == 200
    url = generated.json["files"]["schem"]
    assert client.get(url).status_code == 200
    _, blocks = read_schem(tmp_path / Path(url).name)
    assert {tuple(cell[:3]): cell[3] for cell in preview.json["blocks"]} == {
        position: state for position, state in blocks.items() if state != "minecraft:air"
    }
