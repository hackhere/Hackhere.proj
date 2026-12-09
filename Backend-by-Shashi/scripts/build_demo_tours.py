# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx", "numpy", "pillow", "pyglet<2", "trimesh[easy]"]
# ///
"""Builds the demo hotels' 360° photos and 3D rooms into app/demo/tours/.

Every source is CC0 (public domain) from Poly Haven (https://polyhaven.com): the
photos are their HDRIs' tonemapped JPEGs, and the rooms are assembled from their
furniture models and textures. Nothing shows the demo hotels themselves, so the
tours are marked `sample`.

Which photos and rooms there are, and the direction each photo starts facing, are in
app/demo/tour_scenes.py. Run from Backend-by-Shashi (downloads are cached in
var/cache/polyhaven; the room posters open a window briefly to render):

    uv run scripts/build_demo_tours.py            # everything
    uv run scripts/build_demo_tours.py rooms      # only the 3D rooms and their posters
    uv run scripts/build_demo_tours.py previews   # small panoramas, to pick directions
"""

from __future__ import annotations

import io
import math
import sys
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.demo.tour_scenes import MODELS, PANORAMAS, TOURS_DIR  # noqa: E402

OUT = TOURS_DIR
CACHE = ROOT / "var" / "cache" / "polyhaven"
API = "https://api.polyhaven.com"
CLIENT = httpx.Client(headers={"User-Agent": "travel-verse-demo-build"}, timeout=120)

PANORAMA_SIZE = (4096, 2048)
POSTER_SIZE = (1280, 800)
JPEG_QUALITY = 78


def fetch(url: str, name: str) -> bytes:
    """Downloads once; later runs read the cached copy."""
    path = CACHE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        response = CLIENT.get(url)
        response.raise_for_status()
        path.write_bytes(response.content)
    return path.read_bytes()


def files(asset: str) -> Any:
    response = CLIENT.get(f"{API}/files/{asset}")
    response.raise_for_status()
    return response.json()


def info(asset: str) -> Any:
    response = CLIENT.get(f"{API}/info/{asset}")
    response.raise_for_status()
    return response.json()


def source_panorama(asset: str) -> Image.Image:
    url = files(asset)["tonemapped"]["url"]
    return Image.open(io.BytesIO(fetch(url, f"hdri/{asset}.jpg"))).convert("RGB")


def perspective(pano: Image.Image, heading: float, size: tuple[int, int], fov: float = 100):
    """A flat view from the middle of an equirectangular photo, facing `heading`
    degrees (0 is the photo's centre), like the viewer's first frame."""
    src = np.asarray(pano)
    height, width = src.shape[:2]
    out_w, out_h = size
    focal = (out_w / 2) / math.tan(math.radians(fov) / 2)
    xs = np.arange(out_w) - out_w / 2 + 0.5
    ys = np.arange(out_h) - out_h / 2 + 0.5
    x, y = np.meshgrid(xs, ys)
    lon = np.arctan2(x, focal) + math.radians(heading)
    lat = -np.arctan2(y, np.hypot(x, focal))
    u = ((lon / (2 * math.pi) + 0.5) % 1.0) * (width - 1)
    v = (0.5 - lat / math.pi) * (height - 1)
    return Image.fromarray(src[v.round().astype(int), u.round().astype(int)])


def previews() -> None:
    """Small copies with a heading scale, to choose each photo's starting direction."""
    target = CACHE / "previews"
    target.mkdir(parents=True, exist_ok=True)
    from PIL import ImageDraw

    for asset in PANORAMAS:
        small = source_panorama(asset).resize((1200, 600))
        draw = ImageDraw.Draw(small)
        for degrees in range(-180, 181, 45):
            x = round((degrees / 360 + 0.5) * 1199)
            draw.line([(x, 0), (x, 600)], fill=(255, 0, 0), width=2)
            draw.text((x + 4, 4), str(degrees), fill=(255, 255, 0))
        small.save(target / f"{asset}.jpg", quality=80)
        print("preview", asset)


def build_panoramas() -> None:
    """`{asset}.jpg` (equirectangular, 2:1) and `{asset}-poster.jpg` (its first view)."""
    OUT.mkdir(parents=True, exist_ok=True)
    for asset, heading in PANORAMAS.items():
        pano = source_panorama(asset)
        if pano.size != PANORAMA_SIZE:
            pano = pano.resize(PANORAMA_SIZE, Image.Resampling.LANCZOS)
        pano.save(OUT / f"{asset}.jpg", quality=JPEG_QUALITY, optimize=True, progressive=True)
        poster = perspective(pano, heading, POSTER_SIZE)
        poster.save(OUT / f"{asset}-poster.jpg", quality=80, optimize=True, progressive=True)
        print(f"panorama {asset}: {(OUT / f'{asset}.jpg').stat().st_size // 1024} KB")


# 3D rooms. Poly Haven's models are in metres with +y up, and face +z (a chair's back
# or a bed's headboard is at -z). A room's back wall is at -z; the viewer starts in
# front of it, at +z.


# Small pieces get 512 px textures; large ones keep 1024 px colour. Normal and
# roughness maps are 512 px everywhere: at a phone's size the difference doesn't show.
SMALL = {
    "vintage_oil_lamp",
    "ornate_mirror_01",
    "throw_pillows_01",
    "potted_plant_04",
    "Ottoman_01",
    "ClassicNightstand_01",
}
DETAIL_SIZE = 512


def _shrink(picture: Any, size: int) -> Any:
    if picture is None or max(picture.size) <= size:
        return picture
    return picture.resize((size, size), Image.Resampling.LANCZOS)


def model(asset: str) -> list[Any]:
    """The model's meshes (1k textures, shrunk as above), with their own transforms
    applied."""
    import trimesh

    entry = files(asset)["gltf"]["1k"]["gltf"]
    base = f"models/{asset}/"
    name = Path(entry["url"]).name
    fetch(entry["url"], base + name)
    for relative, part in entry["include"].items():
        fetch(part["url"], base + relative)
    scene = trimesh.load(CACHE / base / name, force="scene")
    meshes = list(scene.dump())
    colour_size = DETAIL_SIZE if asset in SMALL else 1024
    for mesh in meshes:
        material = getattr(mesh.visual, "material", None)
        if material is None:
            continue
        material.baseColorTexture = _shrink(material.baseColorTexture, colour_size)
        for slot in (
            "normalTexture",
            "metallicRoughnessTexture",
            "occlusionTexture",
            "emissiveTexture",
        ):
            setattr(material, slot, _shrink(getattr(material, slot, None), DETAIL_SIZE))
    return meshes


def texture(asset: str) -> Any:
    """A PBR material from a Poly Haven texture (colour, normal, and AO/rough/metal,
    whose channels match glTF's occlusion and metallic-roughness maps)."""
    from trimesh.visual.material import PBRMaterial

    available = files(asset)
    images = {}
    for key in ("Diffuse", "nor_gl", "arm"):
        url = available[key]["1k"]["jpg"]["url"]
        images[key] = Image.open(io.BytesIO(fetch(url, f"textures/{asset}/{Path(url).name}")))
    return PBRMaterial(
        name=asset,
        baseColorTexture=images["Diffuse"],
        normalTexture=images["nor_gl"],
        metallicRoughnessTexture=images["arm"],
        occlusionTexture=images["arm"],
        metallicFactor=1.0,
        roughnessFactor=1.0,
        doubleSided=False,
    )


def surface(
    corners: list[tuple[float, float, float]],
    facing: tuple[float, float, float],
    tile: float,
    material: Any,
) -> Any:
    """A rectangle (corners in order around it) seen only from the `facing` side, its
    texture repeated every `tile` metres."""
    import trimesh
    from trimesh.visual import TextureVisuals

    points = np.array(corners, dtype=float)
    if np.dot(np.cross(points[1] - points[0], points[2] - points[0]), facing) < 0:
        points = points[::-1]
    across = np.linalg.norm(points[1] - points[0])
    down = np.linalg.norm(points[3] - points[0])
    uv = np.array([[0, 0], [across, 0], [across, down], [0, down]]) / tile
    mesh = trimesh.Trimesh(vertices=points, faces=[[0, 1, 2], [0, 2, 3]], process=False)
    mesh.visual = TextureVisuals(uv=uv, material=material)
    return mesh


def paint(colour: tuple[float, float, float]) -> Any:
    """A plain painted surface."""
    from trimesh.visual.material import PBRMaterial

    return PBRMaterial(
        name="paint",
        baseColorFactor=[*colour, 1.0],
        metallicFactor=0.0,
        roughnessFactor=0.9,
        doubleSided=False,
    )


def shell(
    width: float, depth: float, height: float, floor: str, walls: str | tuple[float, float, float]
) -> list[Any]:
    """A floor and four walls that face inwards, so the room can be seen into from
    any side. No ceiling. `walls` is a Poly Haven texture or a paint colour."""
    x, z = width / 2, depth / 2
    floor_material = texture(floor)
    wall_material = texture(walls) if isinstance(walls, str) else paint(walls)
    up = (0.0, 1.0, 0.0)
    return [
        surface([(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)], up, 1.5, floor_material),
        surface(
            [(-x, 0, -z), (x, 0, -z), (x, height, -z), (-x, height, -z)],
            (0, 0, 1),
            2.0,
            wall_material,
        ),
        surface(
            [(-x, 0, z), (x, 0, z), (x, height, z), (-x, height, z)], (0, 0, -1), 2.0, wall_material
        ),
        surface(
            [(-x, 0, -z), (-x, 0, z), (-x, height, z), (-x, height, -z)],
            (1, 0, 0),
            2.0,
            wall_material,
        ),
        surface(
            [(x, 0, -z), (x, 0, z), (x, height, z), (x, height, -z)], (-1, 0, 0), 2.0, wall_material
        ),
    ]


# Each piece: (Poly Haven model, x, y, z, turn in degrees; 0 faces +z, 90 faces +x).
ROOMS: dict[str, dict[str, Any]] = {
    "heritage-room": {
        "size": (4.4, 5.0, 2.6),
        "camera": (20, 36, 7.6),  # turn, tilt down, distance from the middle
        "floor": "wood_floor",
        "walls": "beige_wall_001",
        "pieces": [
            ("GothicBed_01", 0.0, 0.0, -1.43, 0),
            ("ClassicNightstand_01", -1.1, 0.0, -2.27, 0),
            ("ClassicNightstand_01", 1.1, 0.0, -2.27, 0),
            ("vintage_oil_lamp", -1.1, 0.7, -2.27, 0),
            ("vintage_oil_lamp", 1.1, 0.7, -2.27, 30),
            ("Ottoman_01", 0.0, 0.0, 0.05, 0),
            ("ClassicConsole_01", -1.84, 0.0, 0.9, 90),
            ("ornate_mirror_01", -2.19, 1.55, 0.9, 90),
            ("ArmChair_01", 1.55, 0.0, 1.35, -120),
            ("potted_plant_04", -1.84, 0.95, 0.45, 0),
        ],
    },
    "lounge-suite": {
        "size": (4.8, 4.4, 2.6),
        "camera": (15, 38, 7.4),
        "floor": "laminate_floor_02",
        "walls": (0.93, 0.9, 0.85),  # warm white paint
        "pieces": [
            ("Sofa_01", 0.0, 0.0, -1.82, 0),
            ("throw_pillows_01", 0.0, 0.42, -1.78, 0),
            ("coffee_table_round_01", 0.0, 0.0, -0.45, 0),
            ("mid_century_lounge_chair", 1.4, 0.0, 0.9, -133),
            ("ArmChair_01", -1.5, 0.0, 0.9, 131),
            ("ClassicConsole_01", 2.04, 0.0, -1.0, -90),
            ("ornate_mirror_01", 2.39, 1.55, -1.0, -90),
            ("potted_plant_04", 0.3, 0.49, -0.55, 0),
            ("potted_plant_04", 2.04, 0.95, -1.45, 40),
        ],
    },
}


def build_room(name: str) -> Any:
    """The shell plus each piece. A model used twice is stored once and placed twice."""
    import trimesh
    from trimesh.transformations import rotation_matrix, translation_matrix

    room = ROOMS[name]
    scene = trimesh.Scene()
    for index, mesh in enumerate(shell(*room["size"], room["floor"], room["walls"])):
        scene.add_geometry(mesh, geom_name=f"room_{index}")
    stored: dict[str, list[str]] = {}
    for index, (asset, x, y, z, turn) in enumerate(room["pieces"]):
        place = translation_matrix((x, y, z)) @ rotation_matrix(math.radians(turn), (0, 1, 0))
        if asset not in stored:
            stored[asset] = []
            for part, mesh in enumerate(model(asset)):
                geometry = f"{asset}_{part}"
                scene.add_geometry(
                    mesh, geom_name=geometry, node_name=f"{asset}_{index}_{part}", transform=place
                )
                stored[asset].append(geometry)
            continue
        for part, geometry in enumerate(stored[asset]):
            scene.graph.update(
                frame_from=scene.graph.base_frame,
                frame_to=f"{asset}_{index}_{part}",
                matrix=place,
                geometry=geometry,
            )
    return scene


def compact_glb(data: bytes) -> bytes:
    """trimesh stores every texture as PNG, once per use. This keeps each distinct
    picture once, as JPEG unless it has see-through parts (leaves)."""
    import hashlib
    import json
    import struct

    json_length = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20 : 20 + json_length])
    binary = data[20 + json_length + 8 :]
    views = gltf["bufferViews"]
    image_views = {image["bufferView"] for image in gltf.get("images", [])}

    chunks: list[bytes] = []
    new_views: list[dict[str, Any]] = []

    def add(blob: bytes, view: dict[str, Any]) -> int:
        offset = sum(len(c) for c in chunks)
        chunks.append(blob + b"\x00" * (-len(blob) % 4))
        new_views.append(view | {"buffer": 0, "byteOffset": offset, "byteLength": len(blob)})
        return len(new_views) - 1

    remap: dict[int, int] = {}
    for index, view in enumerate(views):
        if index not in image_views:
            start = view.get("byteOffset", 0)
            remap[index] = add(binary[start : start + view["byteLength"]], view)
    for accessor in gltf.get("accessors", []):
        if "bufferView" in accessor:
            accessor["bufferView"] = remap[accessor["bufferView"]]

    images: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    image_remap: dict[int, int] = {}
    for index, image in enumerate(gltf.get("images", [])):
        view = views[image["bufferView"]]
        start = view.get("byteOffset", 0)
        picture = Image.open(io.BytesIO(binary[start : start + view["byteLength"]]))
        key = hashlib.sha256(picture.mode.encode() + picture.tobytes()).hexdigest()
        if key not in seen:
            clear = picture.mode in ("RGBA", "LA") and picture.getchannel("A").getextrema()[0] < 250
            out = io.BytesIO()
            if clear:
                picture.save(out, format="PNG", optimize=True)
                mime = "image/png"
            else:
                picture.convert("RGB").save(out, format="JPEG", quality=85, optimize=True)
                mime = "image/jpeg"
            seen[key] = len(images)
            images.append({"bufferView": add(out.getvalue(), {}), "mimeType": mime})
        image_remap[index] = seen[key]
    for item in gltf.get("textures", []):
        if "source" in item:
            item["source"] = image_remap[item["source"]]
    gltf["images"] = images
    gltf["bufferViews"] = new_views
    body = b"".join(chunks)
    gltf["buffers"] = [{"byteLength": len(body)}]

    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    total = 12 + 8 + len(text) + 8 + len(body)
    return (
        struct.pack("<4sII", b"glTF", 2, total)
        + struct.pack("<I4s", len(text), b"JSON")
        + text
        + struct.pack("<I4s", len(body), b"BIN\x00")
        + body
    )


def room_poster(name: str, scene: Any) -> Image.Image:
    """A view into the room from above and in front, where the viewer starts."""
    from trimesh.transformations import rotation_matrix, translation_matrix

    turn, tilt, distance = ROOMS[name]["camera"]
    scene.camera_transform = (
        translation_matrix((0, 0.3, 0.3))
        @ rotation_matrix(math.radians(turn), (0, 1, 0))
        @ rotation_matrix(math.radians(-tilt), (1, 0, 0))
        @ translation_matrix((0, 0, distance))
    )
    scene.camera.fov = (60, 40)
    png = scene.save_image(resolution=POSTER_SIZE, visible=True, background=(244, 240, 233, 255))
    return Image.open(io.BytesIO(png)).convert("RGB")


def build_rooms() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    assert set(ROOMS) == set(MODELS), "app/demo/tour_scenes.py lists other rooms"
    for name in ROOMS:
        scene = build_room(name)
        path = OUT / f"{name}.glb"
        path.write_bytes(compact_glb(scene.export(file_type="glb")))
        poster = room_poster(name, scene)
        poster.save(OUT / f"{name}-poster.jpg", quality=82, optimize=True, progressive=True)
        print(f"room {name}: {path.stat().st_size // 1024} KB")


def write_credits() -> None:
    """CREDITS.md: every Poly Haven asset used, with its authors. CC0 needs no credit;
    this records where each file came from."""
    used_models = sorted({piece[0] for room in ROOMS.values() for piece in room["pieces"]})
    used_textures = sorted(
        {
            room[key]
            for room in ROOMS.values()
            for key in ("floor", "walls")
            if isinstance(room[key], str)
        }
    )
    lines = [
        "# Credits",
        "",
        "Every file here is built by `scripts/build_demo_tours.py` from CC0 (public-domain)",
        "assets from [Poly Haven](https://polyhaven.com). They show real places and",
        "furniture, not the demo hotels, so the app marks the tours as samples.",
        "",
    ]
    for heading, assets in (
        ("360° photos (HDRIs, tonemapped)", list(PANORAMAS)),
        ("Furniture in the 3D rooms", used_models),
        ("Floor and wall textures", used_textures),
    ):
        lines += [f"## {heading}", ""]
        for asset in assets:
            details = info(asset)
            authors = ", ".join(details.get("authors", {})) or "Poly Haven"
            lines.append(
                f"- [{details['name']}](https://polyhaven.com/a/{asset}) by {authors}, CC0"
            )
        lines.append("")
    (OUT / "CREDITS.md").write_text("\n".join(lines), encoding="utf-8")
    print("credits written")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["previews"]:
            previews()
        case ["rooms"]:
            build_rooms()
        case ["credits"]:
            write_credits()
        case _:
            build_panoramas()
            build_rooms()
            write_credits()
