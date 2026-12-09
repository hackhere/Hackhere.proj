"""Demo data for local runs: made-up hotels, offers, regions and sample tours. Written
to the memory store on first use when DATA_STORE=memory, or to Firestore by
`python -m app.demo.load_firestore`. Nothing here is real: hotels, prices and ratings
are invented and pictures are generated. Tours are real CC0 photos and furniture,
but not of these hotels, so they are marked as samples (app/demo/tour_scenes.py).
"""

from datetime import UTC, date, datetime

from app.core.documents import Documents, dump
from app.demo.tour_scenes import DEMO_TOURS, PANORAMAS, RETIRED_TOURS, TOURS_DIR
from app.features.hotel_details.catalogue_store import write_hotels
from app.features.hotel_details.repository import load_catalogue
from app.features.offers.repository import OfferRecord, offer_path
from app.features.tours.repository import TourRecord, TourStatus, refresh_tour_flags, tour_path

SEEDED_AT = datetime(2026, 12, 1, tzinfo=UTC)

OFFERS = [
    OfferRecord(
        code="WELCOME10",
        title="Welcome to Travel Verse",
        benefit="10% off your first stay",
        terms="Up to ₹1,500 off stays of ₹3,000 or more. Once per guest. Demo offer.",
        image="demo/offer_welcome10.png",
        starts_on=date(2026, 12, 1),
        ends_on=date(2027, 3, 31),
        percent_off=10,
        max_discount_paise=150_000,
        min_spend_paise=300_000,
    ),
    OfferRecord(
        code="GOA2000",
        title="Beach days in Goa",
        benefit="₹2,000 off Goa stays",
        terms="On Goa stays of ₹15,000 or more. Once per guest. Demo offer.",
        image="demo/offer_goa2000.png",
        starts_on=date(2026, 12, 1),
        ends_on=date(2027, 2, 28),
        amount_off_paise=200_000,
        min_spend_paise=1_500_000,
        cities=("Goa",),
    ),
]

REGIONS = {
    "karnataka": {"name": "Karnataka", "cities": ["Bangalore"]},
    "tamil-nadu": {"name": "Tamil Nadu", "cities": ["Chennai", "Coimbatore"]},
    "goa": {"name": "Goa", "cities": ["Goa"]},
    "telangana": {"name": "Telangana", "cities": ["Hyderabad"]},
}


def demo_tours() -> list[TourRecord]:
    """The demo hotels' tours (see app/demo/tour_scenes.py)."""
    return [
        TourRecord(
            id=tour.id,
            hotel_id=tour.hotel_id,
            room_id=tour.room_id,
            kind="model" if tour.kind == "model" else "panorama",
            title=tour.title,
            file=f"demo/tours/{tour.file}",
            content_type="model/gltf-binary" if tour.kind == "model" else "image/jpeg",
            size_bytes=(TOURS_DIR / tour.file).stat().st_size,
            poster=f"demo/tours/{tour.poster}",
            status=TourStatus.APPROVED,
            created_at=SEEDED_AT,
            initial_heading=PANORAMAS.get(tour.scene, 0.0),
            sample=True,
        )
        for tour in DEMO_TOURS
    ]


async def seed_demo(docs: Documents) -> int:
    """Writes the demo data; running it again gives the same result. Returns the
    number of documents written."""
    tours = demo_tours()
    written = await write_hotels(docs, load_catalogue().list_hotels())
    for offer in OFFERS:
        data = dump(offer)
        data.pop("used")  # keep the count of a store that already has uses
        await docs.merge(offer_path(offer.code), data)
    for region_id, region in REGIONS.items():
        await docs.set(f"regions/{region_id}", region)
    for retired in RETIRED_TOURS:
        await docs.delete(tour_path(retired))
    for tour in tours:
        await docs.set(tour_path(tour.id), dump(tour))
    for hotel_id in {tour.hotel_id for tour in tours}:
        await refresh_tour_flags(docs, hotel_id)
    return written + len(OFFERS) + len(REGIONS) + len(tours)
