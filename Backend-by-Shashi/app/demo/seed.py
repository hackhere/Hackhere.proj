"""Demo data for local runs: made-up hotels, offers, regions and sample tours. Written
to the memory store on first use when DATA_STORE=memory, or to Firestore by
`python -m app.demo.load_firestore`. Nothing here is real: hotels, prices and ratings
are invented, pictures are generated, and tours are marked as samples.
"""

from datetime import UTC, date, datetime

from app.core.documents import Documents, dump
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

TOURS = [
    TourRecord(
        id="tour_sample_cubbon_classic",
        hotel_id="htl_cubbon_leaf",
        room_id="rm_cubbon_leaf_classic",
        kind="panorama",
        title="Sample 360° view (not this room)",
        file="demo/sample-panorama.png",
        content_type="image/png",
        size_bytes=0,  # filled in by seed_demo
        poster="demo/tour_sample_cubbon_classic.png",
        status=TourStatus.APPROVED,
        created_at=SEEDED_AT,
        sample=True,
    ),
    TourRecord(
        id="tour_sample_tidewater_model",
        hotel_id="htl_tidewater_marina",
        kind="model",
        title="Sample 3D room (not this hotel)",
        file="demo/sample-room.glb",
        content_type="model/gltf-binary",
        size_bytes=0,
        poster="demo/tour_sample_tidewater_model.png",
        status=TourStatus.APPROVED,
        created_at=SEEDED_AT,
        sample=True,
    ),
]


async def seed_demo(docs: Documents) -> int:
    """Writes the demo data; running it again gives the same result. Returns the
    number of documents written."""
    from dataclasses import replace

    from app.demo.samples import sample_panorama_png, sample_room_glb

    sizes = {"panorama": len(sample_panorama_png()), "model": len(sample_room_glb())}
    written = await write_hotels(docs, load_catalogue().list_hotels())
    for offer in OFFERS:
        data = dump(offer)
        data.pop("used")  # keep the count of a store that already has uses
        await docs.merge(offer_path(offer.code), data)
    for region_id, region in REGIONS.items():
        await docs.set(f"regions/{region_id}", region)
    for tour in TOURS:
        await docs.set(tour_path(tour.id), dump(replace(tour, size_bytes=sizes[tour.kind])))
    for hotel_id in {tour.hotel_id for tour in TOURS}:
        await refresh_tour_flags(docs, hotel_id)
    return written + len(OFFERS) + len(REGIONS) + len(TOURS)
