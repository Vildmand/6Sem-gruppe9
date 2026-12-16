# Kort fortalt: Automatiske tests, der afprøver systemet udefra, på samme måde som hjemmesiden bruger
# det.

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.database import repository
from app.main import app


# Opretter en isoleret testdatabase før hver test.
@pytest.fixture
def client(tmp_path, monkeypatch):

    # Opretter en midlertidig SQLite-database.
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}"
    )

    # Erstatter repositorys normale databaseforbindelse.
    monkeypatch.setattr(repository, "engine", test_engine)

    # Starter FastAPI i et isoleret testmiljø.
    with TestClient(app) as test_client:
        yield test_client

    # Frigiver databaseforbindelser efter testen.
    test_engine.dispose()

# Fælles testdata til oprettelse af sager.
CASE_DATA = {
    "reference": "EMS999",
    "applicant": "Demo Pharma",
    "medicine": "Test A",
    "request_date": "2026-10-15",
    "requested_day": "2027-01-15"
}


# Tester succesfuld oprettelse af en sag.
def test_create_case(client):

    response = client.post("/sager", json=CASE_DATA)

    assert response.status_code == 201
    assert response.json()["status"] == "awaiting_plan"
    assert response.json()["reference"] == CASE_DATA["reference"]


# Tester, at dubletter afvises.
def test_duplicate_case(client):

    first = client.post("/sager", json=CASE_DATA)
    second = client.post("/sager", json=CASE_DATA)

    assert first.status_code == 201
    assert second.status_code == 409

    # Kontrollerer, at der kun er oprettet én sag.
    assert len(client.get("/sager").json()) == 1


# Tester hentning af alle sager.
def test_list_cases(client):

    client.post("/sager", json=CASE_DATA)
    response = client.get("/sager")

    assert response.status_code == 200
    assert len(response.json()) == 1


# Tester hentning af en bestemt sag.
def test_get_case(client):

    created = client.post("/sager", json=CASE_DATA)
    case_id = created.json()["case_id"]

    response = client.get(f"/sager/{case_id}")

    assert response.status_code == 200
    assert response.json()["case_id"] == case_id


# Tester hentning af en ukendt sag.
def test_unknown_case(client):

    response = client.get("/sager/999")

    assert response.status_code == 404
    # Fejlteksten er ren dansk tekst uden ekstra citationstegn.
    assert response.json()["detail"] == "Sagen findes ikke"


# Tester Pydantics validering af ugyldigt input.
def test_invalid_input(client):

    response = client.post(
        "/sager",
        json={"reference": ""}
    )

    assert response.status_code == 422

# Tester det samlede forretningsflow og sagens historik.
def test_case_workflow(client):

    # Opretter en sag.
    response = client.post("/sager", json=CASE_DATA)
    case_id = response.json()["case_id"]

    # Kontrollerer, at rådsmødekalenderen findes (møde 13 = 20. januar 2027, ansøgningsdag 16. september 2026).
    response = client.get("/raadsmoeder")
    assert response.status_code == 200
    assert {"meeting_id": 13, "council_meeting_date": "2027-01-20", "application_day": "2026-09-16"} in response.json()

    # Trin 2: rådsmødet tildeles. Ønsket dag 0 15. januar giver møde 17 (19. maj 2027, ansøgningsdag 13. januar).
    response = client.post(f"/sager/{case_id}/raadsmoede")
    assert response.status_code == 200
    assert response.json()["meeting_id"] == 17
    assert response.json()["status"] == "awaiting_application"
    assert response.json()["deadline"] == "2027-01-13"          # fristen er ansøgningsdagen

    # Trin 3: registrerer modtagelse af ansøgning.
    response = client.post(f"/sager/{case_id}/ansoegning")
    assert response.status_code == 200
    assert response.json()["status"] == "ready_for_validation"

    # Trin 4: anmoder om supplerende materiale.
    response = client.post(
        f"/sager/{case_id}/validering",
        json={"approved": False}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_supplement"

    # Kontrollerer, at en ulovlig statusovergang afvises.
    response = client.post(
        f"/sager/{case_id}/validering",
        json={"approved": True}
    )
    assert response.status_code == 409

    # Registrerer modtagelse af supplerende materiale.
    response = client.post(f"/sager/{case_id}/ansoegning")
    assert response.status_code == 200
    assert response.json()["status"] == "ready_for_validation"

    # Godkender ansøgningsmaterialet. Sagen går til trin 5 (rådsmødet).
    response = client.post(
        f"/sager/{case_id}/validering",
        json={"approved": True}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "under_assessment"

    # Trin 5: sagsbehandleren vurderer materialet tilstrækkeligt. Sagen er klar til rådsmødet (trin 6).
    response = client.post(f"/sager/{case_id}/vurdering", json={"approved": True})
    assert response.status_code == 200
    assert response.json()["status"] == "ready_for_meeting"

    # Kontrollerer sagens historik.
    response = client.get(f"/sager/{case_id}/historik")
    assert response.status_code == 200

    events = response.json()

    # Verificerer antal og rækkefølge af hændelser.
    assert len(events) == 7
    assert [event["event_type"] for event in events] == [
        "request_received",
        "meeting_assigned",
        "application_received",
        "supplement_requested",
        "application_received",
        "validation_approved",
        "assessment_approved"
    ]


# Tester genforsøg efter en midlertidig leveringsfejl.
def test_worker_retry(client):

    from app.database.models import Outbox
    from app.worker import process_outbox

    # Opretter en sag og en tilhørende outbox-hændelse.
    response = client.post("/sager", json=CASE_DATA)
    assert response.status_code == 201
    case_id = response.json()["case_id"]

    # Simulerer et mislykket leveringsforsøg.
    process_outbox(simulate_failure=True)

    # Kontrollerer, at hændelsen stadig afventer levering.
    with repository.new_session() as db:
        row = db.query(Outbox).one()

        assert row.attempts == 1
        assert row.delivery_status == "pending"
        assert row.journal_reference is None

    # Gennemfører et succesfuldt genforsøg.
    process_outbox()

    # Kontrollerer, at leveringen er registreret korrekt.
    with repository.new_session() as db:
        row = db.query(Outbox).one()

        assert row.attempts == 2
        assert row.delivery_status == "sent"
        assert row.journal_reference == f"GO-{row.event_id}"

    # Kontrollerer, at sagens status ikke er påvirket.
    response = client.get(f"/sager/{case_id}")
    assert response.json()["status"] == "awaiting_plan"


# Tester permanent leveringsfejl efter tre forsøg.
def test_worker_failed_delivery(client):

    from app.database.models import Outbox
    from app.worker import process_outbox

    # Opretter en hændelse til journalisering.
    response = client.post("/sager", json=CASE_DATA)
    assert response.status_code == 201

    # Simulerer tre mislykkede leveringsforsøg.
    for _ in range(3):
        process_outbox(simulate_failure=True)

    # Forsøger normal behandling igen.
    process_outbox()

    # Kontrollerer, at hændelsen ikke genbehandles.
    with repository.new_session() as db:
        row = db.query(Outbox).one()

        assert row.attempts == 3
        assert row.delivery_status == "failed"
        assert row.journal_reference is None


# Tester 90-dages-reglen: ansøgningsdagen 13. januar er for tæt på anmodningen,
# så sagen tildeles næste møde (18 = 16. juni 2027, ansøgningsdag 10. februar).
def test_meeting_respects_90_days(client):

    response = client.post("/sager", json={**CASE_DATA, "request_date": "2026-10-17"})
    case_id = response.json()["case_id"]

    response = client.post(f"/sager/{case_id}/raadsmoede")
    assert response.status_code == 200
    assert response.json()["meeting_id"] == 18


# Koordinatoren vælger et andet møde end forslaget: listen viser forslaget først,
# et senere møde kan vælges, og et for tidligt møde afvises med 409.
def test_choose_other_meeting(client):

    case_id = client.post("/sager", json=CASE_DATA).json()["case_id"]

    response = client.get(f"/sager/{case_id}/raadsmoeder")
    assert response.status_code == 200
    assert [m["meeting_id"] for m in response.json()] == [17, 18, 19, 20]
    assert response.json()[0]["suggested"] is True

    response = client.post(f"/sager/{case_id}/raadsmoede", json={"meeting_id": 15})
    assert response.status_code == 409

    response = client.post(f"/sager/{case_id}/raadsmoede", json={"meeting_id": 18, "caseworker": "René"})
    assert response.status_code == 200
    assert response.json()["meeting_id"] == 18
    assert response.json()["caseworker"] == "René"

    # Sagsbehandlerlisten viser antal sager og resterende estimerede timer pr. person.
    response = client.get("/sagsbehandlere")
    rene = next(w for w in response.json() if w["name"] == "René")
    assert (rene["cases"], rene["remaining_hours"], rene["suggested"]) == (1, 62, False)
    assert "hours_next_weeks" in rene


# ML-estimatet for en sag (ResourceEstimationService) og 404 for en ukendt sag.
def test_estimate(client):

    case_id = client.post("/sager", json=CASE_DATA).json()["case_id"]

    response = client.get(f"/sager/{case_id}/estimat")
    assert response.status_code == 200
    assert response.json()["estimated_hours"] == 65
    assert response.json()["preliminary"] is True
    assert response.json()["phase"] == "Processpor"
    assert len(response.json()["weekly_hours"]) == 1            # uden rådsmøde kan kun processporet placeres

    response = client.get("/sager/999/estimat")
    assert response.status_code == 404


# Vurdering (trin 5) er kun tilladt, når den tekniske validering er godkendt.
def test_assessment_before_validation_is_rejected(client):

    case_id = client.post("/sager", json=CASE_DATA).json()["case_id"]
    response = client.post(f"/sager/{case_id}/vurdering", json={"approved": True})
    assert response.status_code == 409


def test_requested_day_within_3_months_is_rejected(client):
    response = client.post("/sager", json={**CASE_DATA, "requested_day": "2026-12-01"})
    assert response.status_code == 409
