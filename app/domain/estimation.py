# Kort fortalt: Giver et skøn over, hvor mange timer en sag vil kræve, ud fra det
# forudsigelsesmodellen har lært af tidligere sager.
#
# ResourceEstimationService: ML-modellens estimat af sagens ressourcebehov, brugt i applikationen.
# Modellen trænes i analyse/train_model.py (lineær regression på afsluttede sager) og gemmer
# sine koefficienter i estimation_model.json. Her beregnes estimatet blot ud fra dem,
# så træning og brug er adskilt, og app-imaget ikke skal have scikit-learn.
# Filen kender intet til database eller API, ligesom resten af domænet.
import json
from pathlib import Path

MODEL_FILE = Path(__file__).with_name("estimation_model.json")

# Hvor stor en del af arbejdet er tilbage, når sagen står i hver status.
# Gruppens antagelse, samme værdier som analyse/capacity.py bruger til Power BI.
WORK_LEFT = {"awaiting_plan": 1.0, "awaiting_application": 0.8, "ready_for_validation": 0.6,
             "awaiting_supplement": 0.7, "under_assessment": 0.3, "ready_for_meeting": 0.1}


class ResourceEstimationService:
    """Estimerer timer for en sag ud fra modellens tre forhold:
    antal suppleringer, sundhedsøkonomisk model (0/1) og andet fagudvalgsmøde (0/1)."""

    def __init__(self, model=None):
        self.model = model or json.loads(MODEL_FILE.read_text(encoding="utf-8"))

    def estimate(self, supplements, health_economic_model=None, expert_committee_meeting_2=None):
        """Estimeret antal timer for hele sagen.
        Ukendte oplysninger (None) erstattes af deres andel i træningsdata, og estimatet
        markeres som foreløbigt (preliminary). Negative suppleringer afvises med ValueError."""
        if supplements is None or supplements < 0:
            raise ValueError("Antal suppleringer skal være 0 eller mere")
        values = {"supplements": supplements, "health_economic_model": health_economic_model,
                  "expert_committee_meeting_2": expert_committee_meeting_2}
        hours = self.model["intercept"]
        for name, value in values.items():
            hours += self.model["coefficients"][name] * (self.model["share"][name] if value is None else value)
        return {"hours": round(hours), "preliminary": any(v is None for v in values.values())}

    def remaining(self, hours, status):
        """Den del af estimatet, der er tilbage i den givne status."""
        return round(hours * WORK_LEFT[status])
