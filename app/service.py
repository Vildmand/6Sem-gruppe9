# Service-laget: koordinerer hver handling.
# Et kald fra API'et går hertil. Service henter sagen via repository, spørger domænet
# om statusskiftet er lovligt, opdaterer næste aktivitet og frist, og gemmer det hele samlet.
# Fejl: KeyError = ukendt sag/møde (404), ValueError = dublet eller brudt regel (409).
from datetime import date

from app.database import repository as repo
from app.database.models import Case
from app.domain import case as rules
from app.domain import timeline

# ---------- Små hjælpere ----------


def _text(value, name):
    """Trim teksten og kræv at der er noget tilbage (også når servicen kaldes uden API'et)."""
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{name} må ikke være tom")
    return value


def _out(case):
    """Sagen som dict til API'et, plus domænets beregnede felter."""
    return {**repo.case_to_dict(case),
            "earliest_meeting_date": timeline.earliest_meeting_date(case.request_date).isoformat(),
            "overdue": timeline.is_overdue(case.deadline)}


def _change(db, case, event_type):
    """Fælles for alle statusskift: tjek reglen, opdatér næste aktivitet og frist,
    og gem sag + hændelse + outbox samlet. Rejser domænet ValueError, gemmes intet."""
    case.status = rules.next_status(case.status, event_type)
    meeting_date = repo.get_meeting(db, case.meeting_id).council_meeting_date if case.meeting_id else None
    case.next_activity = timeline.next_activity(case.status)
    case.deadline = timeline.deadline(case.status, meeting_date)
    repo.save_change(db, case, event_type)
    return _out(case)


# ---------- Funktionerne fra kontrakten ----------

def create_case(reference, applicant, medicine, request_date=None):
    """POST /sager: trin 1, anmodningen fra ansøgerportalen. Uden anmodningsdato bruges dags dato."""
    case = Case(reference=_text(reference, "reference"), applicant=_text(applicant, "applicant"),
                medicine=_text(medicine, "medicine"), request_date=request_date or date.today(),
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


def assign_meeting(case_id, meeting_id):
    """POST /sager/{id}/raadsmoede: trin 2, processpor. Mødets ansøgningsdag (18 uger før)
    skal ligge mindst 90 dage efter anmodningen. Fristen bliver ansøgningsdagen."""
    with repo.new_session() as db:
        case = repo.get_case(db, case_id)
        meeting = repo.get_meeting(db, meeting_id)
        timeline.check_meeting(case.request_date, meeting.council_meeting_date)
        case.meeting_id = meeting.meeting_id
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


def get_history(case_id):
    """GET /sager/{id}/historik: sagens hændelser, ældste først."""
    with repo.new_session() as db:
        repo.get_case(db, case_id)                     # KeyError hvis sagen ikke findes
        return [repo.event_to_dict(e) for e in repo.list_events(db, case_id)]
