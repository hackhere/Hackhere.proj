"""Places a guest can ask to stay near (the `near` search parameter, contract section 6.7).

Coordinates are from OpenStreetMap (Nominatim), checked in December 2026.
"""

from dataclasses import dataclass
from enum import StrEnum


class Kind(StrEnum):
    BEACH = "beach"
    AIRPORT = "airport"
    STATION = "station"
    CENTRE = "centre"
    SIGHT = "sight"


@dataclass(frozen=True)
class Landmark:
    name: str
    kind: Kind
    latitude: float
    longitude: float
    # Other ways guests write it, in lower case. The name itself always matches.
    aliases: tuple[str, ...] = ()


# Words that pick every landmark of a kind, when no landmark is named.
KIND_WORDS: dict[Kind, tuple[str, ...]] = {
    Kind.BEACH: ("beach", "beaches", "sea", "seaside"),
    Kind.AIRPORT: ("airport", "airports"),
    Kind.STATION: ("railway", "station", "stations", "train"),
    Kind.CENTRE: ("centre", "center", "downtown", "city"),
    Kind.SIGHT: (),
}

# How the search names a kind back to the app, as in "near the beach".
KIND_LABELS: dict[Kind, str] = {
    Kind.BEACH: "the beach",
    Kind.AIRPORT: "the airport",
    Kind.STATION: "the railway station",
    Kind.CENTRE: "the city centre",
    Kind.SIGHT: "the sights",
}

# shortcut: a fixed list for the five demo cities; move it to the catalogue so admins
# can add places when hotels open in new cities.
LANDMARKS: tuple[Landmark, ...] = (
    # Goa
    Landmark("Calangute Beach", Kind.BEACH, 15.5425, 73.7556, ("calangute",)),
    Landmark("Baga Beach", Kind.BEACH, 15.5574, 73.7510, ("baga",)),
    Landmark("Anjuna Beach", Kind.BEACH, 15.5761, 73.7402, ("anjuna",)),
    Landmark("Vagator Beach", Kind.BEACH, 15.5976, 73.7335, ("vagator",)),
    Landmark("Palolem Beach", Kind.BEACH, 15.0093, 74.0242, ("palolem",)),
    Landmark("Colva Beach", Kind.BEACH, 15.2858, 73.9105, ("colva",)),
    Landmark("Miramar Beach", Kind.BEACH, 15.4766, 73.8067, ("miramar",)),
    Landmark(
        "Goa International Airport", Kind.AIRPORT, 15.3806, 73.8317, ("dabolim", "goa airport")
    ),
    Landmark(
        "Manohar International Airport", Kind.AIRPORT, 15.7367, 73.8690, ("mopa", "goa airport")
    ),
    Landmark("Madgaon Junction", Kind.STATION, 15.2673, 73.9703, ("madgaon", "margao")),
    Landmark("Thivim Railway Station", Kind.STATION, 15.6295, 73.8770, ("thivim",)),
    Landmark("Panaji", Kind.CENTRE, 15.4987, 73.8284, ("panjim", "church square")),
    Landmark("Fort Aguada", Kind.SIGHT, 15.4924, 73.7736, ("aguada",)),
    Landmark("Basilica of Bom Jesus", Kind.SIGHT, 15.5007, 73.9117, ("bom jesus", "old goa")),
    # Bangalore
    Landmark(
        "Kempegowda International Airport",
        Kind.AIRPORT,
        13.1976,
        77.7075,
        ("kempegowda airport", "bangalore airport", "bengaluru airport"),
    ),
    Landmark(
        "KSR Bengaluru City Junction",
        Kind.STATION,
        12.9781,
        77.5696,
        ("majestic", "ksr", "bangalore station", "bengaluru station"),
    ),
    Landmark("MG Road", Kind.CENTRE, 12.9754, 77.6065, ("m.g. road", "mahatma gandhi road")),
    Landmark("Cubbon Park", Kind.SIGHT, 12.9743, 77.5922, ("cubbon",)),
    Landmark("Bangalore Palace", Kind.SIGHT, 12.9986, 77.5920, ("bengaluru palace",)),
    Landmark("Vidhana Soudha", Kind.SIGHT, 12.9803, 77.5930),
    # Chennai
    Landmark("Marina Beach", Kind.BEACH, 13.0534, 80.2833, ("marina",)),
    Landmark("Elliot's Beach", Kind.BEACH, 12.9973, 80.2709, ("elliots", "besant nagar")),
    Landmark(
        "Chennai International Airport",
        Kind.AIRPORT,
        12.9934,
        80.1726,
        ("chennai airport", "meenambakkam"),
    ),
    Landmark("Chennai Central", Kind.STATION, 13.0826, 80.2763, ("central station",)),
    Landmark("Chennai Egmore", Kind.STATION, 13.0777, 80.2613, ("egmore",)),
    Landmark("T. Nagar", Kind.CENTRE, 13.0386, 80.2336, ("t nagar", "tnagar", "thyagaraya nagar")),
    Landmark("Kapaleeshwarar Temple", Kind.SIGHT, 13.0334, 80.2687, ("kapaleeshwarar", "mylapore")),
    # Coimbatore
    Landmark(
        "Coimbatore International Airport",
        Kind.AIRPORT,
        11.0329,
        77.0427,
        ("coimbatore airport", "peelamedu"),
    ),
    Landmark("Coimbatore Junction", Kind.STATION, 10.9976, 76.9664, ("coimbatore station",)),
    Landmark("Gandhipuram", Kind.CENTRE, 11.0183, 76.9678),
    Landmark("Marudhamalai Temple", Kind.SIGHT, 11.0465, 76.8517, ("marudhamalai", "maruthamalai")),
    Landmark("Isha Yoga Center", Kind.SIGHT, 10.9773, 76.7375, ("isha", "adiyogi", "dhyanalinga")),
    # Hyderabad
    Landmark(
        "Rajiv Gandhi International Airport",
        Kind.AIRPORT,
        17.2312,
        78.4318,
        ("hyderabad airport", "shamshabad"),
    ),
    Landmark("Secunderabad Junction", Kind.STATION, 17.4339, 78.5021, ("secunderabad",)),
    Landmark("Hyderabad Deccan", Kind.STATION, 17.3924, 78.4676, ("nampally",)),
    Landmark("Abids", Kind.CENTRE, 17.3895, 78.4772),
    Landmark("Charminar", Kind.SIGHT, 17.3616, 78.4746),
    Landmark("Golconda Fort", Kind.SIGHT, 17.3834, 78.4011, ("golconda",)),
    Landmark("Hussain Sagar", Kind.SIGHT, 17.4229, 78.4754, ("tank bund",)),
    Landmark("HITEC City", Kind.CENTRE, 17.4490, 78.3831, ("hitech city", "hi-tech city")),
)
