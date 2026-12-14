# Service-laget: koordinerer hver handling.
# Et kald fra API'et går hertil. Service henter sagen via repository, spørger domænet
# om statusskiftet er lovligt, opdaterer næste aktivitet og frist, og gemmer det hele samlet.
# Fejl: KeyError = ukendt sag/møde (404), ValueError = dublet eller ulovlig overgang (409).
from datetime import date

from app.database import repository as repo
from app.database.models import Case
from app.domain import case as rules
from app.domain import timeline

# ---------- Små hjælpere ----------

def _text(value, name):
    """Trim teksten og kræv at der er noget tilbage."""
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{name} må ikke være tom")
    return value


def _date(value):
    """Tillad både "2027-01-15" (tekst) og date-objekter (fra Pydantic)."""
    return date.fromisoformat(value) if isinstance(value, str) else value


def _refresh(case, council_meeting_date=None):
    """Sæt næste aktivitet og frist ud fra sagens status (reglerne ligger i timeline.py)."""
    case.next_activity = timeline.next_activity(case.status)
    case.deadline = timeline.deadline(case.status, case.application_date, council_meeting_date)


def _out(case):
    """Sagen som dict til API'et, plus domænets markering af overskreden frist."""
    return {**repo.case_to_dict(case), "overdue": timeline.is_overdue(case.deadline)}


def _change(db, case, event_type, council_meeting_date=None):
    """Fælles for alle statusskift: tjek reglen, opdatér og gem sag + hændelse + outbox.
    Rejser domænet ValueError, gemmes intet."""
    case.status = rules.next_status(case.status, event_type)
    _refresh(case, council_meeting_date)
    repo.save_change(db, case, event_type)
    return _out(case)


# ---------- Funktionerne fra kontrakten ----------

def create_case(reference, applicant, medicine, application_date=None):
    """POST /sager: opret en ny sag i status awaiting_application."""
    reference = _text(reference, "reference")
    applicant = _text(applicant, "applicant")
    medicine = _text(medicine, "medicine")
    with repo.new_session() as db:
        if repo.reference_exists(db, reference):
            raise ValueError("Referencen findes allerede")
        case = Case(reference=reference, applicant=applicant, medicine=medicine,
                    application_date=_date(application_date), status=rules.START_STATUS)
        _refresh(case)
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


def receive_application(case_id):
    """POST /sager/{id}/ansoegning: ansøgning eller supplement er modtaget."""
    with repo.new_session() as db:
        return _change(db, repo.get_case(db, case_id), "application_received")


def validate_application(case_id, approved):
    """POST /sager/{id}/validering: teknisk validering, godkendt eller afvist."""
    with repo.new_session() as db:
        return _change(db, repo.get_case(db, case_id), rules.validation_event(approved))


def list_meetings():
    """GET /raadsmoeder: alle rådsmøder sorteret efter dato."""
    with repo.new_session() as db:
        return [repo.meeting_to_dict(m) for m in repo.list_meetings(db)]


def assign_meeting(case_id, meeting_id):
    """POST /sager/{id}/raadsmoede: tilknyt sagen et rådsmøde. Fristen bliver mødedatoen."""
    with repo.new_session() as db:
        case = repo.get_case(db, case_id)
        meeting = repo.get_meeting(db, meeting_id)
        case.meeting_id = meeting.meeting_id
        return _change(db, case, "meeting_assigned", meeting.council_meeting_date)


def get_history(case_id):
    """GET /sager/{id}/historik: sagens hændelser, ældste først."""
    with repo.new_session() as db:
        repo.get_case(db, case_id)                     # KeyError hvis sagen ikke findes
        return [repo.event_to_dict(e) for e in repo.list_events(db, case_id)]

