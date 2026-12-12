# Tests af service.py og repository.py mod en rigtig (SQLite-)database. Kør med: pytest
# Hver test får sin egen midlertidige databasefil, så testene aldrig kan slette
# data i den database, som DATABASE_URL peger på.
from datetime import date

import pytest
from sqlalchemy import create_engine

from app import service
from app.database import models, repository as repo


@pytest.fixture(autouse=True)
def tom_database(monkeypatch, tmp_path):
    """Hver test starter med en tom database, hvor kun testmøde 7 er indlæst.
    tmp_path er en midlertidig mappe fra pytest. monkeypatch skifter repository'ets
    engine ud med en ny database i den mappe, kun mens testen kører."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(repo, "engine", engine)
    repo.init_db()
    yield
    engine.dispose()                                     # luk forbindelsen igen


def opret():
    return service.create_case("MAP-001", "Demo Pharma", "Test A", "2027-01-15")


def test_opret_og_hent_sag():
    assert service.list_cases() == []
    case = opret()
    assert case == {"case_id": case["case_id"], "reference": "MAP-001", "applicant": "Demo Pharma",
                    "medicine": "Test A", "application_date": "2027-01-15",
                    "status": "awaiting_application", "next_activity": "Indsend ansøgning",
                    "deadline": "2027-01-15", "meeting_id": None}
    assert service.get_case(case["case_id"]) == case


def test_tekst_trimmes_og_tom_tekst_afvises():
    assert service.create_case("  MAP-002 ", "A", "B")["reference"] == "MAP-002"
    with pytest.raises(ValueError):
        service.create_case("   ", "A", "B")


def test_dublet_og_ukendt_sag():
    opret()
    with pytest.raises(ValueError, match="Referencen findes allerede"):
        opret()
    assert len(service.list_cases()) == 1
    with pytest.raises(KeyError):
        service.get_case(999)


def test_fejl_foer_commit_ruller_alt_tilbage(monkeypatch):
    # Får outbox-rækken til at fejle. Så må hverken sag eller hændelse være gemt.
    def fejl(**kwargs):
        raise RuntimeError("simuleret fejl")
    monkeypatch.setattr(repo, "Outbox", fejl)
    with pytest.raises(RuntimeError):
        opret()
    assert service.list_cases() == []
    with repo.new_session() as db:
        assert repo.list_events(db) == []


def test_accepttesten():
    case_id = opret()["case_id"]
    service.receive_application(case_id)
    assert service.validate_application(case_id, False)["status"] == "awaiting_supplement"
    with pytest.raises(ValueError):                       # direkte godkendelse -> 409
        service.validate_application(case_id, True)
    service.receive_application(case_id)
    service.validate_application(case_id, True)
    with pytest.raises(KeyError):                         # ukendt møde -> 404
        service.assign_meeting(case_id, 999)
    case = service.assign_meeting(case_id, 7)
    assert case["status"] == "meeting_scheduled"
    assert case["deadline"] == "2027-05-21"
    assert case["meeting_id"] == 7

    history = service.get_history(case_id)
    assert [e["event_type"] for e in history] == [
        "request_received", "application_received", "supplement_requested",
        "application_received", "validation_approved", "meeting_assigned"]

    # Worker-delen: én fejl og et vellykket genforsøg på samme hændelse.
    pending = repo.fetch_pending_outbox()
    assert len(pending) == 6
    first = pending[0]["event_id"]
    repo.record_delivery(first)                           # fejl
    result = repo.record_delivery(first, "GO-1")          # succes
    assert result == {"event_id": first, "delivery_status": "sent", "attempts": 2, "journal_reference": "GO-1"}
    assert service.get_case(case_id)["status"] == "meeting_scheduled"   # levering ændrer ikke sagen


def test_tre_fejl_giver_failed():
    opret()
    event_id = repo.fetch_pending_outbox()[0]["event_id"]
    for _ in range(3):
        result = repo.record_delivery(event_id)
    assert result["delivery_status"] == "failed"
    assert repo.fetch_pending_outbox() == []


def test_risiko_og_dashboard():
    # Sag med frist: kan vurderes.
    result = service.get_risk(opret()["case_id"])
    assert set(result) == {"case_id", "risk_score", "at_risk", "method"}
    assert 0 <= result["risk_score"] <= 1
    # Sag uden frist: kan ikke vurderes (ingen gæt).
    no_deadline = service.create_case("MAP-002", "Demo Pharma", "Test B")["case_id"]
    assert service.get_risk(no_deadline)["method"] == "none"
    dashboard = service.get_dashboard()
    assert dashboard["meeting_load"] == [{"meeting_id": 7, "council_meeting_date": "2027-05-21", "cases": 0}]
    # MAP-001 har frist 2027-01-15. Om den er overskredet afhænger af dagens dato.
    assert dashboard["overdue_deadlines"] == (1 if date.today() > date(2027, 1, 15) else 0)


def test_afsluttet_levering_kan_ikke_overskrives():
    opret()
    event_id = repo.fetch_pending_outbox()[0]["event_id"]
    repo.record_delivery(event_id, "GO-1")
    with pytest.raises(ValueError):                     # allerede sent
        repo.record_delivery(event_id)


def test_ukendt_levering():
    with pytest.raises(KeyError):
        repo.record_delivery(999)
