# Risikovurdering (domænet): risikerer sagen at misse sit rådsmøde?
# Bruger ML-modellen fra analyse/model.joblib, hvis den findes.
# Mangler modellen, bruges en simpel regel i stedet, så appen altid virker.
from pathlib import Path

MODEL_PATH = Path(__file__).resolve().parents[2] / "analyse" / "model.joblib"


def rule_score(days_left, supplements, step):
    """Simpel regel (fallback): samme antagelser som de syntetiske data, uden støj."""
    score = 0.6 * (days_left < 30) + 0.25 * supplements + 0.15 * (step < 2) - 0.4 * (step == 4)
    return min(max(score, 0.0), 1.0)          # hold tallet mellem 0 og 1


def predict(days_left, supplements, step):
    """Returnér (risk_score, at_risk, method). method er "model" eller "rule"."""
    if MODEL_PATH.exists():
        import joblib                          # importeres kun når modellen findes
        model = joblib.load(MODEL_PATH)
        score = float(model.predict_proba([[days_left, supplements, step]])[0][1])
        method = "model"
    else:
        score = rule_score(days_left, supplements, step)
        method = "rule"
    return round(score, 2), score >= 0.5, method
