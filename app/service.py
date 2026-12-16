# Kort fortalt: Systemets dirigent. For hver handling, fx godkend materiale, sørger filen for, at
# reglerne bliver tjekket, og at alt gemmes samlet.
#
# Service-laget: koordinerer hver handling.
# Et kald fra API'et går hertil. Service henter sagen via repository, spørger domænet
# om statusskiftet er lovligt, opdaterer næste aktivitet og frist, og gemmer det hele samlet.
# Fejl: KeyError = ukendt sag/møde (404), ValueError = dublet eller brudt regel (409).
from datetime import date, timedelta

from app.database import repository as repo
from app.database.models import Case
from app.domain import case as rules
from app.domain import estimation, timeline
from app.domain.estimation import ResourceEstimationService

# Domain service med ML-modellens koefficienter (indlæses én gang ved opstart).
estimator = ResourceEstimationService()

# ---------- Små hjælpere ----------


def _text(value, name):
    """Trim teksten og kræv at der er noget tilbage (også når servicen kaldes uden API'et)."""
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{name} må ikke være tom")
    return value


def _out(case):
    """Sagen som dict til API'et, plus domænets markering af overskreden frist."""
    return {**repo.case_to_dict(case), "overdue": timeline.is_overdue(case.deadline)}


def _change(db, case, event_type):
    """Fælles for alle statusskift: tjek reglen, opdatér næste aktivitet og frist,
    og gem sag + hændelse + outbox samlet. Rejser domænet ValueError, gemmes intet."""
    case.status = rules.next_status(case.status, event_type)
    meeting_date = repo.get_meeting(db, case.meeting_id).council_meeting_date if case.meeting_id else None
    case.next_activity = timeline.next_activity(case.status)
    case.deadline = timeline.deadline(case.status, meeting_date)
    repo.save_change(db, case, event_type)
    return _out(case)


# Hvor mange uger frem "travlhed de næste uger" på /sagsbehandlere ser.
NEXT_WEEKS = 4


def _estimate(db, case, today=None):
    """ML-estimatet for sagen. Antal suppleringer tælles i historikken. Sundhedsøkonomisk model og
    andet fagudvalgsmøde registreres endnu ikke, så estimatet er foreløbigt (se estimation.py).
    De resterende timer fordeles også på uger, så det tunge arbejde ligger op til rådsmødet."""
    supplements = repo.count_events(db, case.case_id, "supplement_requested")
    result = estimator.estimate(supplements)
    meeting_date = repo.get_meeting(db, case.meeting_id).council_meeting_date if case.meeting_id else None
    plan = estimator.weekly_plan(result["hours"], case.status, meeting_date, today)
    return {"case_id": case.case_id, "supplements": supplements, "estimated_hours": result["hours"],
            "remaining_hours": estimator.remaining(result["hours"], case.status),
            "phase": estimation.CURRENT_PHASE[case.status],
            "weekly_hours": [{"week": week, "hours": round(h, 1)} for week, h in plan.items()],
            "preliminary": result["preliminary"]}


def _load(db, today=None):
    """Pr. sagsbehandler: resterende estimerede timer i alt og timer de næste NEXT_WEEKS uger."""
    today = today or date.today()
    horizon = today + timedelta(weeks=NEXT_WEEKS)
    load = {}
    for case in repo.list_cases(db):
        if case.caseworker:
            estimate = _estimate(db, case, today)
            person = load.setdefault(case.caseworker, {"remaining": 0, "next_weeks": 0.0})
            person["remaining"] += estimate["remaining_hours"]
            person["next_weeks"] += sum(w["hours"] for w in estimate["weekly_hours"] if w["week"] < horizon)
    return load


def _remaining_hours(db):
    """Resterende estimerede timer pr. sagsbehandler, fx {"Brian": 120, "Mie": 31}."""
    return {name: person["remaining"] for name, person in _load(db).items()}


# ---------- Funktionerne fra kontrakten ----------

def create_case(reference, applicant, medicine, request_date=None, requested_day=None):
    """POST /sager: trin 1, anmodningen fra ansøgerportalen med ansøgerens ønskede dag 0.
    Uden anmodningsdato bruges dags dato. Uden ønsket dag 0 bruges den tidligste mulige."""
    request_date = request_date or date.today()
    requested_day = requested_day or timeline.default_requested_day(request_date)
    if requested_day < timeline.default_requested_day(request_date):
        raise ValueError("Ønsket dag 0 skal ligge mindst 3 måneder efter anmodningen")
    case = Case(reference=_text(reference, "reference"), applicant=_text(applicant, "applicant"),
                medicine=_text(medicine, "medicine"), request_date=request_date,
                requested_day=requested_day,
                status=rules.START_STATUS, next_activity=timeline.next_activity(rules.START_STATUS))
    with repo.new_session() as db:
        if repo.reference_exists(db, case.reference):
            raise ValueError("Referencen findes allerede")
        repo.save_change(db, case, rules.START_EVENT)   # hændelsen request_received
        return _out(case)


def list_cases():
    """GET /sager: alle sager ([] hvis der ingen er)."""
    with repo.new_session() as db:
        return [_out(c) for c in repo.list_cases(db)]


def get_case(case_id):
    """GET /sager/{id}: én sag."""
    with repo.new_session() as db:
        return _out(repo.get_case(db, case_id))


def list_meetings():
    """GET /raadsmoeder: alle rådsmøder sorteret efter dato."""
    with repo.new_session() as db:
        return [repo.meeting_to_dict(m) for m in repo.list_meetings(db)]


def _choices(db, case):
    """Møderne koordinatoren kan vælge for sagen, forslaget først (domænereglen meeting_choices)."""
    meetings = {m.council_meeting_date: m for m in repo.list_meetings(db)}
    return [meetings[d] for d in timeline.meeting_choices(case.request_date, case.requested_day, meetings)]


def meeting_choices(case_id):
    """GET /sager/{id}/raadsmoeder: forslaget og de næste møder. Forslaget er markeret med suggested."""
    with repo.new_session() as db:
        choices = _choices(db, repo.get_case(db, case_id))
        return [{**repo.meeting_to_dict(m), "suggested": i == 0} for i, m in enumerate(choices)]


def estimate_case(case_id):
    """GET /sager/{id}/estimat: ML-modellens estimat af sagens timer og den resterende del."""
    with repo.new_session() as db:
        return _estimate(db, repo.get_case(db, case_id))


def list_caseworkers():
    """GET /sagsbehandlere: hver sagsbehandler med antal sager, resterende estimerede timer og timer
    de næste 4 uger (efter trinfordelingen). suggested = færrest resterende timer ifølge ML-estimatet."""
    with repo.new_session() as db:
        counts, load = repo.caseworker_counts(db), _load(db)
    suggested = rules.suggest_caseworker({n: p["remaining"] for n, p in load.items()})
    empty = {"remaining": 0, "next_weeks": 0}
    return [{"name": n, "cases": counts.get(n, 0), "remaining_hours": load.get(n, empty)["remaining"],
             "hours_next_weeks": round(load.get(n, empty)["next_weeks"]), "suggested": n == suggested}
            for n in rules.CASEWORKERS]


def assign_meeting(case_id, meeting_id=None, caseworker=None):
    """POST /sager/{id}/raadsmoede: trin 2, processpor. Uden meeting_id får sagen forslaget: det rådsmøde,
    hvis ansøgningsdag (18 uger før) ligger tættest på den ønskede dag 0. Passer det ikke, kan koordinatoren
    vælge et af de næste møder. Andre møder afvises (409). Fristen bliver ansøgningsdagen.
    Sagsbehandleren vælges samtidig. Uden navn får sagen den med færrest resterende estimerede timer."""
    with repo.new_session() as db:
        case = repo.get_case(db, case_id)
        if caseworker is None:
            caseworker = rules.suggest_caseworker(_remaining_hours(db))
        if caseworker not in rules.CASEWORKERS:
            raise ValueError("Ukendt sagsbehandler")
        choices = _choices(db, case)
        if meeting_id is None:
            chosen = choices[0]
        else:
            chosen = repo.get_meeting(db, meeting_id)            # KeyError (404) hvis mødet ikke findes
            if chosen not in choices:
                raise ValueError("Rådsmødet kan ikke vælges: vælg forslaget eller et af de næste møder")
        case.meeting_id = chosen.meeting_id
        case.caseworker = caseworker
        return _change(db, case, "meeting_assigned")


def receive_application(case_id):
    """POST /sager/{id}/ansoegning: trin 3, ansøgning eller supplement er modtaget.
    Første gang gemmes dagens dato som ansøgningsdato."""
    with repo.new_session() as db:
        case = repo.get_case(db, case_id)
        if case.application_date is None and case.status == "awaiting_application":
            case.application_date = date.today()
        return _change(db, case, "application_received")


def validate_application(case_id, approved):
    """POST /sager/{id}/validering: trin 4, teknisk validering, godkendt eller afvist."""
    with repo.new_session() as db:
        return _change(db, repo.get_case(db, case_id), rules.validation_event(approved))


def assess_application(case_id, approved):
    """POST /sager/{id}/vurdering: trin 5, sagsbehandleren vurderer om materialet er tilstrækkeligt
    til rådsmødet. Ja giver klar til rådsmøde, nej giver et nyt supplement."""
    with repo.new_session() as db:
        return _change(db, repo.get_case(db, case_id), rules.assessment_event(approved))


def seed_demo_cases():
    """6 demosager ved opstart, fordelt på de 5 sagsbehandlere og på forskellige trin, så man kan se
    hvem der har flest sager. Kører kun hvis demosagerne ikke allerede findes (DEMO_DATA=1 i compose.yaml)."""
    with repo.new_session() as db:
        if repo.reference_exists(db, "EMS101"):
            return
    # (reference, lægemiddel, sagsbehandler, hvor langt sagen er nået)
    demo = [("EMS101", "Test D", "Brian", 0), ("EMS102", "Test E", "Mie", 1), ("EMS103", "Test F", "Nicklas", 2),
            ("EMS104", "Test G", "René", 3), ("EMS105", "Test H", "Tobias", 4), ("EMS106", "Test I", "Brian", 1)]
    for reference, medicine, caseworker, progress in demo:
        case_id = create_case(reference, "Demo Pharma", medicine, date(2026, 10, 15), date(2027, 1, 15))["case_id"]
        assign_meeting(case_id, caseworker=caseworker)                  # trin 2: afventer ansøgning
        if progress >= 1:
            receive_application(case_id)                                 # trin 3: klar til validering
        if progress == 2:
            validate_application(case_id, False)                         # afventer supplement
        if progress >= 3:
            validate_application(case_id, True)                          # trin 5: under vurdering
        if progress == 4:
            assess_application(case_id, True)                            # trin 6: klar til rådsmøde


def get_history(case_id):
    """GET /sager/{id}/historik: sagens hændelser, ældste først."""
    with repo.new_session() as db:
        repo.get_case(db, case_id)                     # KeyError hvis sagen ikke findes
        return [repo.event_to_dict(e) for e in repo.list_events(db, case_id)]
