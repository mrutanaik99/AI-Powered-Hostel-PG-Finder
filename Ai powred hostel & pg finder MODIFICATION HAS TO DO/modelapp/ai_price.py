import pandas as pd
from sklearn.linear_model import LinearRegression


data = pd.DataFrame({
    "wifi": [1, 1, 0, 0, 1, 0],
    "food": [1, 0, 1, 0, 1, 0],
    "ac": [1, 0, 0, 0, 1, 1],
    "price": [9000, 7000, 6500, 5000, 10000, 7500],
})

X = data[["wifi", "food", "ac"]]
y = data["price"]

model = LinearRegression()
model.fit(X, y)


def predict_price(wifi, food, ac):
    input_data = pd.DataFrame([{
        "wifi": wifi,
        "food": food,
        "ac": ac,
    }])

    predicted_price = model.predict(input_data)[0]

    return round(predicted_price)