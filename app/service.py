# Service-laget: koordinerer hver handling.
# Et kald fra API'et går hertil. Service henter sagen via repository, spørger domænet
# om statusskiftet er lovligt, opdaterer næste aktivitet og frist, og gemmer det hele samlet.
# Fejl: KeyError = ukendt sag/møde (404), ValueError = dublet eller ulovlig overgang (409).
from datetime import date

from app.database import repository as repo
from app.database.models import Case
from app.domain import case as rules
from app.domain import risk, timeline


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


def _change(db, case, event_type, council_meeting_date=None):
    """Fælles for alle statusskift: tjek reglen, opdatér og gem sag + hændelse + outbox.
    Rejser domænet ValueError, gemmes intet."""
    case.status = rules.next_status(case.status, event_type)
    _refresh(case, council_meeting_date)
    repo.save_change(db, case, event_type)
    return repo.case_to_dict(case)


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
        return repo.case_to_dict(case)


def list_cases():
    """GET /sager: alle sager ([] hvis der ingen er)."""
    with repo.new_session() as db:
        return [repo.case_to_dict(c) for c in repo.list_cases(db)]


def get_case(case_id):
    """GET /sager/{id}: én sag."""
    with repo.new_session() as db:
        return repo.case_to_dict(repo.get_case(db, case_id))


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


# ---------- Udvidelser: risikovurdering (ML) og dashboard (se docs/planned-extensions.md) ----------

def _risk(db, case):
    """Beregn risikoen for én sag ud fra de tre tal modellen er trænet på."""
    # Uden frist har vi ingen dato at regne ud fra. Så gætter vi ikke, men svarer "kan ikke vurderes".
    if case.deadline is None:
        return {"case_id": case.case_id, "risk_score": None, "at_risk": None, "method": "none"}
    days_left = (case.deadline - date.today()).days      # dage til fristen
    # Hvor mange gange er ansøgningen sendt retur?
    supplements = sum(e.event_type == "supplement_requested" for e in repo.list_events(db, case.case_id))
    # Hvor langt er sagen nået (0-4)?
    step = rules.STATUSES.index(case.status)
    risk_score, at_risk, method = risk.predict(days_left, supplements, step)
    return {"case_id": case.case_id, "risk_score": risk_score, "at_risk": at_risk, "method": method}


def get_risk(case_id):
    """GET /sager/{id}/risiko: demoscore for om sagen risikerer at misse sin frist (syntetiske data)."""
    with repo.new_session() as db:
        return _risk(db, repo.get_case(db, case_id))


def get_dashboard():
    """GET /dashboard: de tre nøgletal til dashboardet."""
    with repo.new_session() as db:
        cases = repo.list_cases(db)
        # Belægning: hvor mange sager er tilknyttet hvert rådsmøde?
        meeting_load = [dict(repo.meeting_to_dict(m), cases=sum(c.meeting_id == m.meeting_id for c in cases))
                        for m in repo.list_meetings(db)]
        return {
            "meeting_load": meeting_load,
            "cases_at_risk": sum(_risk(db, c)["at_risk"] is True for c in cases),   # "kan ikke vurderes" tæller ikke med
            "overdue_deadlines": sum(timeline.is_overdue(c.deadline) for c in cases),
        }
