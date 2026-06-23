# your_app/ml/recommender.py

import numpy as np
from sklearn.neighbors import NearestNeighbors


def property_to_features(prop):
    return [
        prop.price,
        int(prop.wifi),
        int(prop.food),
        int(prop.ac),
        int(prop.parking),
        int(prop.power_backup),
        int(prop.cctv),
        int(prop.security_guard),
        int(prop.biometric_entry),
        int(prop.single_bed),
        int(prop.double_bed),
        prop.available_rooms,
    ]


def train_model(properties):
    if not properties:
        return None, None

    X = np.array([property_to_features(p) for p in properties])

    model = NearestNeighbors(n_neighbors=min(5, len(properties)))
    model.fit(X)

    return model, X


def get_recommendations(model, X, properties, user_vector):
    if model is None:
        return []

    distances, indices = model.kneighbors([user_vector])

    return [properties[i] for i in indices[0]]