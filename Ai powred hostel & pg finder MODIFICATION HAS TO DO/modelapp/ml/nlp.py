# your_app/ml/nlp.py

import re


def parse_query(query):
    query = query.lower()

    price = 8000
    if "cheap" in query or "low" in query or "budget" in query:
        price = 3000
    elif "expensive" in query or "premium" in query:
        price = 15000

    return {
        "price": price,
        "wifi": "wifi" in query,
        "ac": "ac" in query,
        "food": "food" in query,
        "parking": "parking" in query,
        "pg": "pg" in query,
        "hostel": "hostel" in query,
        "male": "male" in query,
        "female": "female" in query,
    }


def query_to_vector(filters):
    return [
        filters["price"],
        int(filters["wifi"]),
        int(filters["food"]),
        int(filters["ac"]),
        int(filters["parking"]),
        0,  # power_backup
        0,  # cctv
        0,  # security_guard
        0,  # biometric
        0,  # single bed
        0,  # double bed
        1,  # available rooms
    ]