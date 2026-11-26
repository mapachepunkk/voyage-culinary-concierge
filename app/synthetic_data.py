"""Synthetic catalog of destinations, flights, stays, and protein-focused meals.

Covers Kyoto, Lisbon, and Oaxaca with local vegetarian and high-protein dining
options plus simple kitchenette grocery staples. Contains no external API calls
or personal data.
"""

from __future__ import annotations

from typing import Any

SYNTHETIC_DESTINATIONS: dict[str, dict[str, Any]] = {
    "kyoto": {
        "city": "Kyoto",
        "country": "Japan",
        "airport_code": "KIX",
        "best_season": "Spring & Autumn",
        "climate_summary": "Mild days (14-21C), crisp evenings; light rain jacket recommended.",
        "local_highlights": [
            "Fushimi Inari early-morning cedar trail",
            "Nishiki Market artisanal tofu & yuba tasting",
            "Arashiyama bamboo grove & riverside walk",
        ],
        "flights": [
            {
                "flight_id": "SYN-KY-101",
                "carrier": "Horizon Synthetic Air",
                "cabin": "Economy",
                "roundtrip_usd": 780.0,
                "duration_hours": 11.5,
                "stops": 0,
            },
            {
                "flight_id": "SYN-KY-204",
                "carrier": "Pacific Breeze Airways",
                "cabin": "Economy Saver",
                "roundtrip_usd": 620.0,
                "duration_hours": 14.0,
                "stops": 1,
            },
        ],
        "accommodations": [
            {
                "hotel_id": "STAY-KY-01",
                "name": "Kamo River Boutique Ryokan",
                "neighborhood": "Nakagyo Ward",
                "nightly_usd": 165.0,
                "rating": 4.8,
                "amenities": ["wifi", "breakfast", "onsen", "kitchenette"],
            },
            {
                "hotel_id": "STAY-KY-02",
                "name": "Gion Lantern Studio Suites",
                "neighborhood": "Higashiyama",
                "nightly_usd": 98.0,
                "rating": 4.5,
                "amenities": ["wifi", "laundry", "kitchenette"],
            },
        ],
        "culinary_spots": [
            {
                "name": "Nanzenji Tofu & Yuba Kitchen",
                "meal_type": "dinner",
                "avg_cost_usd": 30.0,
                "protein_g": 38,
                "dietary_tags": ["vegetarian", "vegan", "high-protein", "dairy-free", "nut-free"],
                "signature_dish": "Fresh yuba (tofu skin) hotpot with grilled miso-glazed firm tofu and edamame",
            },
            {
                "name": "Uji Morning Grain & Soy Bar",
                "meal_type": "breakfast",
                "avg_cost_usd": 13.0,
                "protein_g": 28,
                "dietary_tags": ["vegetarian", "high-protein", "gluten-free"],
                "signature_dish": "Savory tamagoyaki, natto, chilled silken tofu, and multigrain rice",
            },
            {
                "name": "Nishiki Buckwheat & Tempeh Atelier",
                "meal_type": "lunch",
                "avg_cost_usd": 19.0,
                "protein_g": 34,
                "dietary_tags": ["vegetarian", "vegan", "high-protein", "gluten-free"],
                "signature_dish": "100% buckwheat juwari soba with seared sesame tempeh and mountain greens",
            },
        ],
        "quick_prep_groceries": [
            {
                "item": "Unsweetened high-protein soy milk, boiled eggs & salted edamame pods ($7)",
                "protein_g": 42,
            },
            {
                "item": "Baked sesame tofu blocks, Greek-style skyr cup & seasonal citrus ($8)",
                "protein_g": 45,
            },
            {
                "item": "Roasted black soybeans (kuromame), cottage cheese & matcha ($7)",
                "protein_g": 38,
            },
        ],
    },
    "lisbon": {
        "city": "Lisbon",
        "country": "Portugal",
        "airport_code": "LIS",
        "best_season": "Spring & Early Autumn",
        "climate_summary": "Sunny coastal breeze (17-25C); comfortable walking shoes essential for hills.",
        "local_highlights": [
            "Alfama historic tram & miradouro sunrise",
            "Belém waterfront maritime promenade",
            "LX Factory artisan bookshop & tile workshop",
        ],
        "flights": [
            {
                "flight_id": "SYN-LS-110",
                "carrier": "Atlantic Synthetic Air",
                "cabin": "Economy",
                "roundtrip_usd": 590.0,
                "duration_hours": 8.0,
                "stops": 0,
            },
            {
                "flight_id": "SYN-LS-219",
                "carrier": "Iberia Demo Connect",
                "cabin": "Economy Saver",
                "roundtrip_usd": 470.0,
                "duration_hours": 10.5,
                "stops": 1,
            },
        ],
        "accommodations": [
            {
                "hotel_id": "STAY-LS-01",
                "name": "Chiado Azulejo Courtyard Suites",
                "neighborhood": "Chiado",
                "nightly_usd": 145.0,
                "rating": 4.7,
                "amenities": ["wifi", "breakfast", "rooftop", "kitchenette"],
            },
            {
                "hotel_id": "STAY-LS-02",
                "name": "Baixa Sunny Studio Lofts",
                "neighborhood": "Baixa",
                "nightly_usd": 88.0,
                "rating": 4.4,
                "amenities": ["wifi", "kitchenette", "laundry"],
            },
        ],
        "culinary_spots": [
            {
                "name": "Jardim da Estrela Legume Bistro",
                "meal_type": "lunch",
                "avg_cost_usd": 19.0,
                "protein_g": 35,
                "dietary_tags": ["vegetarian", "vegan", "high-protein", "gluten-free", "dairy-free"],
                "signature_dish": "Smoked paprika chickpea & red lentil stew with roasted seitan medallions",
            },
            {
                "name": "Alfama Morning Protein Cafe",
                "meal_type": "breakfast",
                "avg_cost_usd": 12.0,
                "protein_g": 31,
                "dietary_tags": ["vegetarian", "high-protein", "nut-free"],
                "signature_dish": "Whipped quark bowl with hemp hearts, egg-white herb frittata & rye toast",
            },
            {
                "name": "Principe Real Harvest Table",
                "meal_type": "dinner",
                "avg_cost_usd": 28.0,
                "protein_g": 36,
                "dietary_tags": ["vegetarian", "vegan", "high-protein", "gluten-free", "nut-free"],
                "signature_dish": "Charred tempeh & white bean cataplana in garlic-herb tomato broth",
            },
        ],
        "quick_prep_groceries": [
            {
                "item": "Portuguese lupini beans (tremocos), plain skyr tubs & pumpkin seeds ($6)",
                "protein_g": 46,
            },
            {
                "item": "Fresh queijo fresco, roasted chickpeas & Algarve oranges ($7)",
                "protein_g": 40,
            },
            {
                "item": "High-protein oat yogurt, hemp seeds & marinated tofu slices ($7)",
                "protein_g": 41,
            },
        ],
    },
    "oaxaca": {
        "city": "Oaxaca",
        "country": "Mexico",
        "airport_code": "OAX",
        "best_season": "October through April",
        "climate_summary": "Warm, dry mountain valley days (22-28C), cool evenings (12C).",
        "local_highlights": [
            "Monte Albán Zapotec hilltop ruins",
            "Mercado 20 de Noviembre heirloom corn & cacao walk",
            "Hierve el Agua petrified mineral springs",
        ],
        "flights": [
            {
                "flight_id": "SYN-OX-105",
                "carrier": "Sierra Synthetic Airlines",
                "cabin": "Economy",
                "roundtrip_usd": 410.0,
                "duration_hours": 5.5,
                "stops": 0,
            },
            {
                "flight_id": "SYN-OX-208",
                "carrier": "Valley Connect Air",
                "cabin": "Economy Saver",
                "roundtrip_usd": 325.0,
                "duration_hours": 7.5,
                "stops": 1,
            },
        ],
        "accommodations": [
            {
                "hotel_id": "STAY-OX-01",
                "name": "Casa Cantera Courtyard Hotel",
                "neighborhood": "Centro Histórico",
                "nightly_usd": 120.0,
                "rating": 4.8,
                "amenities": ["wifi", "breakfast", "courtyard", "kitchenette"],
            },
            {
                "hotel_id": "STAY-OX-02",
                "name": "Jalatlaco Adobe Casitas",
                "neighborhood": "Barrio de Jalatlaco",
                "nightly_usd": 74.0,
                "rating": 4.6,
                "amenities": ["wifi", "kitchenette", "laundry"],
            },
        ],
        "culinary_spots": [
            {
                "name": "Milpa Ancestral Bean & Seed Kitchen",
                "meal_type": "breakfast",
                "avg_cost_usd": 11.0,
                "protein_g": 32,
                "dietary_tags": ["vegetarian", "vegan", "high-protein", "gluten-free", "dairy-free", "nut-free"],
                "signature_dish": "Blue-corn tetelas stuffed with black beans, toasted pepita mash & avocado",
            },
            {
                "name": "Tierra del Sol Botanico",
                "meal_type": "lunch",
                "avg_cost_usd": 16.0,
                "protein_g": 35,
                "dietary_tags": ["vegetarian", "vegan", "high-protein", "gluten-free"],
                "signature_dish": "Heirloom lentil & chickpea enfrijoladas with grilled nopales and amaranth",
            },
            {
                "name": "Reforma Slow Hearth",
                "meal_type": "dinner",
                "avg_cost_usd": 27.0,
                "protein_g": 37,
                "dietary_tags": ["vegetarian", "high-protein", "gluten-free"],
                "signature_dish": "Seared panela cheese & roasted mushroom bowl in pumpkin-seed pipian verde",
            },
        ],
        "quick_prep_groceries": [
            {
                "item": "Toasted pumpkin seeds (pepitas), Greek yogurt & fresh papaya ($6)",
                "protein_g": 43,
            },
            {
                "item": "Low-fat panela cheese, black bean hummus & nixtamalized tortillas ($7)",
                "protein_g": 44,
            },
            {
                "item": "Puffed amaranth, chia pudding & roasted garbanzos ($6)",
                "protein_g": 38,
            },
        ],
    },
}


def resolve_city_key(city_query: str) -> str | None:
    """Normalize a destination query to a known catalog key."""
    cleaned = city_query.strip().lower()
    for key, record in SYNTHETIC_DESTINATIONS.items():
        if (
            key in cleaned
            or cleaned in key
            or record["country"].lower() in cleaned
            or record["airport_code"].lower() == cleaned
        ):
            return key
    return None
