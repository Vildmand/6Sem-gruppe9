# Træner risikomodellen på de syntetiske sager og gemmer den som analyse/model.joblib.
# Kør fra projektets rod (efter generate_data.py): python analyse/train_model.py
import csv
from pathlib import Path

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split

FOLDER = Path(__file__).parent

# 1. Læs data: X = de tre tal om sagen, y = missede den rådsmødet (0/1).
with open(FOLDER / "cases.csv") as f:
    rows = list(csv.DictReader(f))
X = [[int(r["days_left"]), int(r["supplements"]), int(r["step"])] for r in rows]
y = [int(r["missed_meeting"]) for r in rows]

# 2. Del i træningsdata (80 %) og testdata (20 %), så vi kan måle på sager modellen ikke har set.
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 3. Logistisk regression: en simpel model der giver en sandsynlighed mellem 0 og 1.
model = LogisticRegression()
model.fit(X_train, y_train)

# 4. Accuracy = andelen af testsager modellen gætter rigtigt.
# OBS: data er opdigtet ud fra vores egne antagelser, så tallet viser kun at kæden virker,
# ikke at modellen kan forudsige rigtige sager.
print(f"Accuracy på syntetiske testdata: {model.score(X_test, y_test):.0%}")

# 5. Gem modellen. risk.py indlæser den, hvis filen findes. Filen committes ikke (står i .gitignore).
joblib.dump(model, FOLDER / "model.joblib")
print(f"Model gemt i {FOLDER / 'model.joblib'}")
