"""Curated vanilla Java 1.20.1 blocks for each part of the house."""

PARTS = {
    "floor": "바닥",
    "wall": "외벽",
    "corner": "모서리",
    "roof": "지붕",
    "door": "문",
}

# Labels and approximate colors used by the material picker and 3D preview.
DEFAULT_WINDOW_GLASS = "glass"
GLASS_BLOCKS = {
    DEFAULT_WINDOW_GLASS: ("투명 유리", "#c4e9f4"),
    "tinted_glass": ("차광 유리", "#4f4356"),
    "white_stained_glass": ("하얀색 색유리", "#e9ecec"),
    "orange_stained_glass": ("주황색 색유리", "#ee8a29"),
    "magenta_stained_glass": ("자홍색 색유리", "#bf50bd"),
    "light_blue_stained_glass": ("하늘색 색유리", "#55bade"),
    "yellow_stained_glass": ("노란색 색유리", "#edce43"),
    "lime_stained_glass": ("연두색 색유리", "#8cc62d"),
    "pink_stained_glass": ("분홍색 색유리", "#e88cb5"),
    "gray_stained_glass": ("회색 색유리", "#53585e"),
    "light_gray_stained_glass": ("회백색 색유리", "#a2a29e"),
    "cyan_stained_glass": ("청록색 색유리", "#2896a0"),
    "purple_stained_glass": ("보라색 색유리", "#8643ae"),
    "blue_stained_glass": ("파란색 색유리", "#4550ac"),
    "brown_stained_glass": ("갈색 색유리", "#825735"),
    "green_stained_glass": ("초록색 색유리", "#647d31"),
    "red_stained_glass": ("빨간색 색유리", "#b8443d"),
    "black_stained_glass": ("검은색 색유리", "#333035"),
}

GLASS_PANES = {
    "glass_pane": ("투명 유리판", GLASS_BLOCKS[DEFAULT_WINDOW_GLASS][1]),
    **{
        f"{block}_pane": (f"{label}판", color)
        for block, (label, color) in GLASS_BLOCKS.items()
        if block.endswith("_stained_glass")
    },
}
WINDOW_GLASS = {**GLASS_BLOCKS, **GLASS_PANES}

BLOCKS = {
    **WINDOW_GLASS,
    "stone_bricks": ("석재 벽돌", "#888888"),
    "oak_planks": ("참나무 판자", "#b8945f"),
    "spruce_planks": ("가문비나무 판자", "#795935"),
    "birch_planks": ("자작나무 판자", "#d7c185"),
    "bricks": ("벽돌", "#a45846"),
    "white_concrete": ("하얀색 콘크리트", "#e4e7e7"),
    "oak_log": ("참나무 원목", "#6b4f2a"),
    "spruce_log": ("가문비나무 원목", "#4c3824"),
    "birch_log": ("자작나무 원목", "#d7d1bb"),
    "polished_andesite": ("윤나는 안산암", "#898b8a"),
    "oak_slab": ("참나무 반 블록", "#b8945f"),
    "spruce_slab": ("가문비나무 반 블록", "#795935"),
    "stone_brick_slab": ("석재 벽돌 반 블록", "#888888"),
    "smooth_quartz_slab": ("매끄러운 석영 반 블록", "#ece5da"),
    "oak_door": ("참나무 문", "#946b3c"),
    "spruce_door": ("가문비나무 문", "#654626"),
    "birch_door": ("자작나무 문", "#d2b975"),
    "dark_oak_door": ("짙은 참나무 문", "#49311e"),
}

OPTIONS = {
    "floor": ("stone_bricks", "oak_planks", "spruce_planks", "birch_planks", "polished_andesite"),
    "wall": ("oak_planks", "spruce_planks", "stone_bricks", "bricks", "white_concrete"),
    "corner": ("oak_log", "spruce_log", "birch_log", "polished_andesite", "bricks"),
    "roof": ("oak_slab", "spruce_slab", "stone_brick_slab", "smooth_quartz_slab"),
    "door": ("oak_door", "spruce_door", "birch_door", "dark_oak_door"),
}

PRESETS = {
    "classic": {
        "label": "기본 참나무 집",
        "materials": {
            "floor": "stone_bricks", "wall": "oak_planks", "corner": "oak_log",
            "roof": "oak_slab", "door": "oak_door",
        },
    },
    "cabin": {
        "label": "가문비 오두막",
        "materials": {
            "floor": "spruce_planks", "wall": "spruce_planks", "corner": "spruce_log",
            "roof": "spruce_slab", "door": "spruce_door",
        },
    },
    "brick": {
        "label": "벽돌 주택",
        "materials": {
            "floor": "birch_planks", "wall": "bricks", "corner": "bricks",
            "roof": "stone_brick_slab", "door": "dark_oak_door",
        },
    },
    "modern": {
        "label": "화이트 모던",
        "materials": {
            "floor": "polished_andesite", "wall": "white_concrete", "corner": "polished_andesite",
            "roof": "smooth_quartz_slab", "door": "birch_door",
        },
    },
}


def resolve_materials(selection):
    if not isinstance(selection, dict) or selection.keys() - PARTS.keys():
        raise ValueError("건축 재료는 바닥·외벽·모서리·지붕·문에 지정할 수 있습니다.")
    materials = {**PRESETS["classic"]["materials"], **selection}
    for part, block in materials.items():
        if block not in OPTIONS[part]:
            raise ValueError(f"{PARTS[part]}에 사용할 수 없는 재료입니다. 재료 목록에서 선택해주세요.")
    return materials
