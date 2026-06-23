# ml_model.py
import pandas as pd
from sklearn.linear_model import LinearRegression

def train_price_model(properties):
    data = []
    for p in properties:
        data.append({
            'price': p.price,
            'wifi': int(p.wifi),
            'food': int(p.food),
            'ac': int(p.ac),
        })

    df = pd.DataFrame(data)

    X = df[['wifi', 'food', 'ac']]
    y = df['price']

    model = LinearRegression()
    model.fit(X, y)

    return model