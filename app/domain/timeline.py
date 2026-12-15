# Tidslinjen (domænet): næste aktivitet, frist, ansøgningsdag, 90-dages-reglen og rådsmødekalenderen.
# Teksterne er danske, fordi de vises direkte i brugerfladen.
from datetime import date, timedelta

# Hvert rådsmøde har en fast ansøgningsdag (dag 0) 18 uger før. Alle ansøgninger fra den dag tages op på mødet.
ASSESSMENT_WEEKS = 18
# Anmodningen skal komme mindst 90 dage (3 måneder) før ansøgningsdagen.
MIN_DAYS_BEFORE_APPLICATION = 90

# Næste aktivitet for hver status.
NEXT_ACTIVITY = {
    "awaiting_plan": "Vælg rådsmøde",
    "awaiting_application": "Indsend ansøgning",
    "ready_for_validation": "Validér materiale",
    "awaiting_supplement": "Indsend supplement",
    "under_assessment": "Forbered rådsmøde",
}


def next_activity(status):
    """Teksten der fortæller koordinatoren, hvad der skal ske nu."""
    return NEXT_ACTIVITY[status]


def application_day(council_meeting_date):
    """Ansøgningsdagen (dag 0) for et rådsmøde: 18 uger før mødet."""
    return council_meeting_date - timedelta(weeks=ASSESSMENT_WEEKS)


def deadline(status, council_meeting_date=None):
    """Ingen frist før der er valgt rådsmøde. Mens sagen venter på ansøgningen, er fristen
    ansøgningsdagen. Derefter er fristen rådsmødet."""
    if status == "awaiting_plan":
        return None
    if status == "awaiting_application":
        return application_day(council_meeting_date)
    return council_meeting_date


def is_overdue(deadline_date, today=None):
    """True hvis fristen er passeret. Ændrer ikke sagens status, det er kun en markering."""
    today = today or date.today()
    return deadline_date is not None and deadline_date < today


def earliest_meeting_date(request_date):
    """Den tidligste dato et rådsmøde må have: 90 dage til ansøgningsdagen og så 18 uger."""
    return request_date + timedelta(days=MIN_DAYS_BEFORE_APPLICATION, weeks=ASSESSMENT_WEEKS)


def check_meeting(request_date, council_meeting_date):
    """Rejs ValueError (409), hvis mødets ansøgningsdag ligger mindre end 90 dage efter anmodningen."""
    if council_meeting_date < earliest_meeting_date(request_date):
        raise ValueError(f"Ansøgningsdagen skal ligge mindst {MIN_DAYS_BEFORE_APPLICATION} dage efter anmodningen")


def council_meetings(year):
    """Rådsmøderne i et år: 3. onsdag i hver måned, intet i juli og et ekstra møde 1. onsdag i september."""
    def wednesday(month, number):
        first = date(year, month, 1)
        first_wednesday = first + timedelta(days=(2 - first.weekday()) % 7)   # mandag=0, onsdag=2
        return first_wednesday + timedelta(weeks=number - 1)

    meetings = [wednesday(month, 3) for month in range(1, 13) if month != 7]
    meetings.append(wednesday(9, 1))
    return sorted(meetings)
