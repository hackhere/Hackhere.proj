"""The demo hotels' 360° photos and 3D rooms: which files exist, and which hotel and
room each one is shown for.

The files are in app/demo/tours/, built by `uv run scripts/build_demo_tours.py`
from CC0 (public-domain) material from Poly Haven (https://polyhaven.com): real
photos and furniture, but not of these made-up hotels, so every tour is `sample`.
"""

from dataclasses import dataclass
from pathlib import Path

TOURS_DIR = Path(__file__).parent / "tours"

# 360° photos: Poly Haven HDRI id -> the direction (degrees, 0 is the photo's centre,
# positive turns right) the viewer starts facing. The posters show that view.
PANORAMAS: dict[str, float] = {
    "hotel_room": 100,  # the bed
    "lythwood_room": -165,  # the twin beds
    "cayley_interior": -25,  # the balcony doors and the sea
    "fireplace": 60,  # the sofa and the painting
    "modern_bathroom": -15,  # the bath under the skylight
    "wooden_lounge": -20,
    "reading_room": 40,
    "ballroom": 0,
    "comfy_cafe": -120,
    "veranda": 10,  # the garden
    "secluded_beach": -10,  # the cove
    "sundowner_overlook": -115,  # the sea past the lawn
    "illovo_beach_balcony": 95,  # the beach below
}

# 3D rooms, assembled from Poly Haven furniture (see the build script).
MODELS = ("heritage-room", "lounge-suite")


@dataclass(frozen=True)
class DemoTour:
    hotel_id: str
    scene: str  # a PANORAMAS or MODELS name
    title: str
    room_id: str | None = None

    @property
    def kind(self) -> str:
        return "model" if self.scene in MODELS else "panorama"

    @property
    def id(self) -> str:
        return f"tour_{self.hotel_id.removeprefix('htl_')}_{self.scene.replace('-', '_')}"

    @property
    def file(self) -> str:
        return f"{self.scene}.glb" if self.kind == "model" else f"{self.scene}.jpg"

    @property
    def poster(self) -> str:
        return f"{self.scene}-poster.jpg"


def _hotel(hotel_id: str, *tours: tuple[str, str, str | None]) -> list[DemoTour]:
    return [DemoTour(hotel_id, scene, title, room_id) for scene, title, room_id in tours]


# For each hotel: a place in the hotel, and one or two of its rooms.
DEMO_TOURS: list[DemoTour] = [
    *_hotel(
        "htl_cubbon_leaf",
        ("reading_room", "Reading lounge", None),
        ("hotel_room", "Classic room", "rm_cubbon_leaf_classic"),
    ),
    *_hotel(
        "htl_brick_lane",
        ("comfy_cafe", "Café", None),
        ("lythwood_room", "Twin room", "rm_brick_lane_twin"),
    ),
    *_hotel(
        "htl_orbit_whitefield",
        ("wooden_lounge", "Residents' lounge", None),
        ("hotel_room", "Studio", "rm_orbit_studio"),
        ("lounge-suite", "Two-bedroom suite living room in 3D", "rm_orbit_two_bed"),
    ),
    *_hotel(
        "htl_tidewater_marina",
        ("illovo_beach_balcony", "Sea-view terrace", None),
        ("cayley_interior", "Sea-view room", "rm_tidewater_sea"),
    ),
    *_hotel(
        "htl_verandah_mylapore",
        ("veranda", "Veranda", None),
        ("lythwood_room", "Heritage room", "rm_verandah_heritage"),
        ("heritage-room", "Heritage room in 3D", "rm_verandah_heritage"),
    ),
    *_hotel(
        "htl_glasshouse_omr",
        ("ballroom", "Banquet hall", None),
        ("hotel_room", "Business room", "rm_glasshouse_business"),
        ("lounge-suite", "Executive suite in 3D", "rm_glasshouse_exec"),
    ),
    *_hotel(
        "htl_banyan_court",
        ("reading_room", "Lounge", None),
        ("lythwood_room", "Family room", "rm_banyan_family"),
        ("heritage-room", "Deluxe room in 3D", "rm_banyan_deluxe"),
    ),
    *_hotel(
        "htl_loom_house",
        ("comfy_cafe", "Café", None),
        ("lythwood_room", "Twin room", "rm_loom_twin"),
    ),
    *_hotel(
        "htl_siruvani_retreat",
        ("veranda", "Garden veranda", None),
        ("fireplace", "Cottage with fireplace", "rm_siruvani_cottage"),
        ("lythwood_room", "Valley room", "rm_siruvani_valley"),
    ),
    *_hotel(
        "htl_palmera_cliff",
        ("sundowner_overlook", "Cliff-top lawn", None),
        ("cayley_interior", "Deluxe sea-view room", "rm_palmera_deluxe_sea"),
        ("modern_bathroom", "Villa bathroom", "rm_palmera_villa"),
        ("lounge-suite", "Villa living room in 3D", "rm_palmera_villa"),
    ),
    *_hotel(
        "htl_sandbar_bay",
        ("secluded_beach", "The beach", None),
        ("veranda", "Garden cottage veranda", "rm_sandbar_garden"),
    ),
    *_hotel(
        "htl_blue_door_inn",
        ("ballroom", "Heritage hall", None),
        ("lythwood_room", "Heritage room", "rm_blue_door_heritage"),
        ("heritage-room", "Heritage room in 3D", "rm_blue_door_heritage"),
    ),
    *_hotel(
        "htl_jubilee_terrace",
        ("ballroom", "Ballroom", None),
        ("hotel_room", "Premier room", "rm_jubilee_premier"),
        ("lounge-suite", "Suite living room in 3D", "rm_jubilee_suite"),
    ),
    *_hotel(
        "htl_skyline_hitec",
        ("wooden_lounge", "Lounge", None),
        ("hotel_room", "Studio", "rm_skyline_studio"),
        ("lounge-suite", "Suite living room in 3D", "rm_skyline_suite"),
    ),
    *_hotel(
        "htl_lantern_inn",
        ("reading_room", "Lounge", None),
        ("hotel_room", "Standard room", "rm_lantern_standard"),
        ("heritage-room", "Family room in 3D", "rm_lantern_family"),
    ),
]

# The generated placeholders the demo used before; removed when the demo is loaded.
RETIRED_TOURS = ("tour_sample_cubbon_classic", "tour_sample_tidewater_model")
