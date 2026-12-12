# Tidslinjen (domænet): hvad er næste aktivitet, og hvornår er fristen?
# Teksterne er danske, fordi de vises direkte i brugerfladen.
from datetime import date

# Næste aktivitet for hver status (fra kontraktens tabel).
NEXT_ACTIVITY = {
    "awaiting_application": "Indsend ansøgning",
    "ready_for_validation": "Validér materiale",
    "awaiting_supplement": "Indsend supplement",
    "under_assessment": "Vælg rådsmøde",
    "meeting_scheduled": "Forbered rådsmøde",
}


def next_activity(status):
    """Teksten der fortæller koordinatoren, hvad der skal ske nu."""
    return NEXT_ACTIVITY[status]


def deadline(status, application_date=None, council_meeting_date=None):
    """Fristen for næste aktivitet. Kun to statusser har en frist, resten giver None."""
    if status == "awaiting_application":
        return application_date        # aftalt indsendelsesdato (kan være None)
    if status == "meeting_scheduled":
        return council_meeting_date    # datoen for rådsmødet
    return None


def is_overdue(deadline_date, today=None):
    """True hvis fristen er passeret. Ændrer ikke sagens status, det er kun en markering."""
    today = today or date.today()
    return deadline_date is not None and deadline_date < today
