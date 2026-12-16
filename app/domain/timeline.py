# Kort fortalt: Holder styr på kalenderen: hvornår rådsmøderne ligger, hvornår ansøgningen senest skal
# komme, og hvad der skal ske som det næste i sagen.
#
# Tidslinjen (domænet): næste aktivitet, frist, ansøgningsdag, 90-dages-reglen og rådsmødekalenderen.
# Teksterne er danske, fordi de vises direkte i brugerfladen.
from datetime import date, timedelta

# Hvert rådsmøde har en fast ansøgningsdag (dag 0) 18 uger før. Alle ansøgninger fra den dag tages op på mødet.
ASSESSMENT_WEEKS = 18
# Anmodningen skal komme mindst 90 dage (3 måneder) før ansøgningsdagen.
MIN_DAYS_BEFORE_APPLICATION = 90

# Næste aktivitet for hver status.
NEXT_ACTIVITY = {
    "awaiting_plan": "Tildel rådsmøde",
    "awaiting_application": "Indsend ansøgning",
    "ready_for_validation": "Validér materiale",
    "awaiting_supplement": "Indsend supplement",
    "under_assessment": "Vurdér materiale",
    "ready_for_meeting": "Klar til rådsmøde",
}


def next_activity(status):
    """Teksten der fortæller koordinatoren, hvad der skal ske nu."""
    return NEXT_ACTIVITY[status]


def application_day(council_meeting_date):
    """Ansøgningsdagen (dag 0) for et rådsmøde: 18 uger før mødet."""
    return council_meeting_date - timedelta(weeks=ASSESSMENT_WEEKS)


def deadline(status, council_meeting_date=None):
    """Ingen frist før der er tildelt et rådsmøde. Mens sagen venter på ansøgningen, er fristen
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


def default_requested_day(request_date):
    """Ønsker ansøgeren ingen bestemt dag 0, bruges den tidligste: 90 dage efter anmodningen."""
    return request_date + timedelta(days=MIN_DAYS_BEFORE_APPLICATION)


def assign_meeting_date(request_date, requested_day, meeting_dates):
    """Medicinrådet retter ansøgerens ønskede dag 0 til: sagen tildeles det rådsmøde, hvis ansøgningsdag
    ligger tættest på den ønskede dag. Ansøgningsdagen skal ligge mindst 90 dage efter anmodningen.
    Rejs ValueError (409), hvis kalenderen ikke har et sådant møde."""
    possible = [d for d in sorted(meeting_dates) if d >= earliest_meeting_date(request_date)]
    if not possible:
        raise ValueError("Der er intet rådsmøde i kalenderen, som sagen kan nå")
    return min(possible, key=lambda d: abs((application_day(d) - requested_day).days))


# Hvor mange møder efter forslaget koordinatoren kan vælge imellem, hvis forslaget ikke passer.
LATER_CHOICES = 3


def meeting_choices(request_date, requested_day, meeting_dates):
    """De møder koordinatoren kan vælge i trin 2: forslaget (tættest på ønsket dag 0) først,
    og derefter de næste møder i kalenderen. Alle ligger efter forslaget, så 90-dages-reglen holder."""
    suggested = assign_meeting_date(request_date, requested_day, meeting_dates)
    later = [d for d in sorted(meeting_dates) if d > suggested][:LATER_CHOICES]
    return [suggested, *later]


def council_meetings(year):
    """Rådsmøderne i et år: 3. onsdag i hver måned, intet i juli og et ekstra møde 1. onsdag i september."""
    def wednesday(month, number):
        first = date(year, month, 1)
        first_wednesday = first + timedelta(days=(2 - first.weekday()) % 7)   # mandag=0, onsdag=2
        return first_wednesday + timedelta(weeks=number - 1)

    meetings = [wednesday(month, 3) for month in range(1, 13) if month != 7]
    meetings.append(wednesday(9, 1))
    return sorted(meetings)
