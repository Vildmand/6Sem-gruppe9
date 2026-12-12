# Forudsiger ressourcebehov: hvor mange timer vil hver åben sag kræve?
# Modellen lærer af de afsluttede sager i history.csv (hvor timeforbruget er kendt) og
# forudsiger timerne for de 100 nuværende sager i cases.csv. Power BI lægger dem sammen pr. medarbejder og afdeling.
# Kør fra projektets rod (efter generate_data.py): python analyse/train_model.py
import csv
from pathlib import Path

from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

FOLDER = Path(__file__).parent / "data"
FEATURES = ["supplements", "health_economic_model", "expert_committee_meeting_2"]

# 1. Læs de afsluttede sager (kendt timeforbrug) og de nuværende sager (skal forudsiges).
def read(name):
    with open(FOLDER / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


finished = read("history.csv")
open_cases = read("cases.csv")


def features(case):
    """De tre tal modellen bruger for én sag."""
    return [int(case[name]) for name in FEATURES]


X = [features(c) for c in finished]
y = [int(c["actual_hours"]) for c in finished]

# 2. Test modellen: træn på 80 % af de afsluttede sager og mål på de sidste 20 %.
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
model = LinearRegression().fit(X_train, y_train)
error = mean_absolute_error(y_test, model.predict(X_test))
print(f"Afsluttede sager: {len(finished)}, nuværende sager: {len(open_cases)}")
print(f"Gennemsnitlig fejl (MAE) på testsager: {error:.1f} timer")

# 3. Træn igen på alle afsluttede sager, og vis hvad modellen har lært.
#    Fx: "en ekstra supplering koster ca. 15 timer".
model = LinearRegression().fit(X, y)
print(f"Grundtimer: {model.intercept_:.0f}")
for name, coefficient in zip(FEATURES, model.coef_):
    print(f"  +{coefficient:.0f} timer pr. {name}")

# 4. Forudsig timer for de nuværende sager og gem dem til Power BI.
# OBS: data er opdigtet ud fra vores egne antagelser, så modellen viser kun at kæden virker.
with open(FOLDER / "forecast.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow(["case_id", "predicted_hours"])
    for case in open_cases:
        writer.writerow([case["case_id"], round(model.predict([features(case)])[0])])
print(f"Forudsigelser gemt i {FOLDER / 'forecast.csv'}")
