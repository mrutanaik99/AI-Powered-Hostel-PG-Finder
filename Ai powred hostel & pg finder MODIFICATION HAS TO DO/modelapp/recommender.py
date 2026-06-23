# modelapp\recommender.py
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

def recommend_properties(properties, user_preferences):
    scored = []

    for p in properties:
        score = 0

        # ======================
        # 💰 PRICE MATCH
        # ======================
        if user_preferences.get('max_price'):
            if p.price <= user_preferences['max_price']:
                score += 20
            else:
                score -= 10

        # ======================
        # 📍 LOCATION MATCH
        # ======================
        if user_preferences.get('location'):
            if user_preferences['location'].lower() in p.location.lower():
                score += 25

        # ======================
        # 📶 FACILITIES
        # ======================
        if user_preferences.get('wifi') and p.wifi:
            score += 10

        if user_preferences.get('food') and p.food:
            score += 10

        if user_preferences.get('ac') and p.ac:
            score += 8

        # ======================
        # 🛏 ROOM TYPE
        # ======================
        if user_preferences.get('room') == 'single' and p.single_bed:
            score += 10

        if user_preferences.get('room') == 'double' and p.double_bed:
            score += 10

        # ======================
        # 💧 WATER
        # ======================
        if p.water_supply == '24_7':
            score += 10
        elif p.water_supply == 'daily':
            score += 5

        # ======================
        # ⚡ ELECTRICITY
        # ======================
        if p.electricity_supply == '24_7':
            score += 10
        elif p.electricity_supply == 'afternoon_cut':
            score += 5

        # ======================
        # ⭐ RATING
        # ======================
        score += p.average_rating * 2

        # ======================
        # 🛑 AVAILABILITY
        # ======================
        if p.available_rooms > 0:
            score += 15
        else:
            score -= 50

        scored.append((score, p))

    # Sort by score DESC
    scored.sort(key=lambda x: x[0], reverse=True)

    return [p for score, p in scored]