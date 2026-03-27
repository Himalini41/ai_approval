import numpy as np
import os
import pandas as pd
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.layers import Dense

MODEL_PATH = "approval_model.h5"
DATA_PATH = "data.csv"   # your dataset file

def train_and_save_model():

    # ===== LOAD DATASET =====
    if os.path.exists(DATA_PATH):
        data = pd.read_csv(DATA_PATH)

        X = data[['Faculty_Quality', 'Institution_Validity', 'Academic_Performance']].values
        y = data['Result'].values
    else:
        # fallback dummy data
        X = np.array([
            [80,70,60],
            [50,40,30],
            [90,85,88],
            [30,25,20],
            [75,80,70],
            [45,50,40]
        ])
        y = np.array([1,0,1,0,1,0])

    # ===== BUILD MODEL =====
    model = Sequential()
    model.add(Dense(16, activation='relu', input_shape=(3,)))
    model.add(Dense(8, activation='relu'))
    model.add(Dense(1, activation='sigmoid'))

    model.compile(loss='binary_crossentropy', optimizer='adam', metrics=['accuracy'])

    # ===== TRAIN =====
    model.fit(X, y, epochs=200, verbose=0)

    # ===== SAVE MODEL =====
    model.save("approval_model.keras")   # updated format

    return model


def load_or_train():
    if os.path.exists("approval_model.keras"):
        return load_model("approval_model.keras")
    else:
        return train_and_save_model()