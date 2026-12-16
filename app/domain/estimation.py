# Kort fortalt: Giver et skøn over, hvor mange timer en sag vil kræve, ud fra det
# forudsigelsesmodellen har lært af tidligere sager, og hvornår timerne falder: mest i de sidste
# 90 dage før rådsmødet, hvor fagudvalget vurderer sagen.
#
# ResourceEstimationService: ML-modellens estimat af sagens ressourcebehov, brugt i applikationen.
# Modellen trænes i analyse/train_model.py (lineær regression på afsluttede sager) og gemmer
# sine koefficienter i estimation_model.json. Her beregnes estimatet blot ud fra dem,
# så træning og brug er adskilt, og app-imaget ikke skal have scikit-learn.
# Filen kender intet til database eller API, ligesom resten af domænet.
import json
from datetime import date, timedelta
from pathlib import Path

from app.domain.timeline import application_day

MODEL_FILE = Path(__file__).with_name("estimation_model.json")

# Hvordan sagens timer fordeler sig på trinnene (gruppens antagelse, ikke målt).
# Det tunge arbejde ligger i Vurdering, de sidste 90 dage før rådsmødet, hvor fagudvalget arbejder.
# Trin 1 (Anmodning) kommer automatisk fra ansøgerportalen og koster ingen sagsbehandlertimer.
PHASES = [
    ("Processpor", 0.05),           # trin 2: rådsmøde og sagsbehandler tildeles
    ("Ansøgning", 0.05),            # trin 3: dialog med ansøger frem til ansøgningsdagen (dag 0)
    ("Teknisk validering", 0.10),   # trin 4: fra dag 0 til 90 dage før rådsmødet
    ("Vurdering", 0.70),            # trin 5: de sidste 90 dage, stigende jo tættere på rådsmødet
    ("Rådsmøde", 0.10),             # trin 6: ugen før rådsmødet
]

# Det trin hver status står på. Alt fra dette trin og frem er arbejde, der er tilbage.
# En supplering sender sagen tilbage til Ansøgning (og koster ekstra timer via modellen).
CURRENT_PHASE = {"awaiting_plan": "Processpor", "awaiting_application": "Ansøgning",
                 "awaiting_supplement": "Ansøgning", "ready_for_validation": "Teknisk validering",
                 "under_assessment": "Vurdering", "ready_for_meeting": "Rådsmøde"}

# Fagudvalgets vurdering ligger i de sidste 90 dage før rådsmødet.
ASSESSMENT_DAYS = 90


def work_left(status):
    """Andel af sagens timer, der er tilbage i den givne status (fx 0,8 under vurdering)."""
    names = [name for name, _ in PHASES]
    return round(sum(share for _, share in PHASES[names.index(CURRENT_PHASE[status]):]), 2)


def _monday(day):
    return day - timedelta(days=day.weekday())


def _spread(hours, start, end, today, rising=False):
    """Fordel timerne på ugerne (mandage) fra ugen med start til ugen før ugen med end. Uger før i dag
    springes over, og deres andel flyttes til de resterende uger. rising: vægt 1, 2, 3 ... så sidste uge
    får mest. Er vinduet passeret, ligger timerne i denne uge."""
    weeks = [_monday(start)]
    while weeks[-1] + timedelta(weeks=1) < _monday(end):
        weeks.append(weeks[-1] + timedelta(weeks=1))
    weights = {w: (i + 1 if rising else 1) for i, w in enumerate(weeks) if w >= _monday(today)}
    if not weights:                                   # vinduet er passeret: arbejdet ligger i denne uge
        return {_monday(today): hours}
    total = sum(weights.values())
    return {w: hours * weight / total for w, weight in weights.items()}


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
        """Den del af estimatet, der er tilbage i den givne status (efter trinfordelingen i PHASES)."""
        return round(hours * work_left(status))

    def weekly_plan(self, hours, status, council_meeting_date=None, today=None):
        """Timerne der er tilbage, fordelt på kalenderuger: {mandag: timer}.
        Hvert trin har sit tidsvindue regnet baglæns fra rådsmødet. Vurdering stiger uge for uge frem
        mod mødet. Uden rådsmøde (trin 2) kan kun processporet placeres, nemlig i denne uge."""
        today = today or date.today()
        names = [name for name, _ in PHASES]
        if council_meeting_date is None:
            return {_monday(today): hours * dict(PHASES)["Processpor"]}
        day0 = application_day(council_meeting_date)                       # dag 0, 18 uger før
        assessment_start = council_meeting_date - timedelta(days=ASSESSMENT_DAYS)
        meeting_week = council_meeting_date - timedelta(weeks=1)
        windows = {"Processpor": (today, today, False),
                   "Ansøgning": (today, day0, False),
                   "Teknisk validering": (day0, assessment_start, False),
                   "Vurdering": (assessment_start, meeting_week, True),
                   "Rådsmøde": (meeting_week, council_meeting_date, False)}
        plan = {}
        for name, share in PHASES[names.index(CURRENT_PHASE[status]):]:
            start, end, rising = windows[name]
            for week, h in _spread(hours * share, start, end, today, rising).items():
                plan[week] = plan.get(week, 0) + h
        return dict(sorted(plan.items()))
