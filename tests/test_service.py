# Kort fortalt: Automatiske tests af hele sagsforløbet med en rigtig database, herunder at intet går
# tabt ved fejl.
#
# Tests af service.py og repository.py mod en rigtig (SQLite-)database. Kør med: pytest
# Hver test får sin egen midlertidige databasefil, så testene aldrig kan slette
# data i den database, som DATABASE_URL peger på.
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine

from app import service
from app.database import repository as repo

MARCH_2027 = 15              # rådsmøde 15 = 17. marts 2027, ansøgningsdag 11. november 2026 (passeret)
MAY_2027 = 17                # rådsmøde 17 = 19. maj 2027, ansøgningsdag 13. januar 2027
JUNE_2027 = 18               # rådsmøde 18 = 16. juni 2027, ansøgningsdag 10. februar 2027


@pytest.fixture(autouse=True)
def tom_database(monkeypatch, tmp_path):
    """Hver test starter med en tom database, hvor kun rådsmøderne for 2026-2027 er indlæst.
    monkeypatch skifter repository'ets engine ud med en ny database i tmp_path, kun mens testen kører."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(repo, "engine", engine)
    repo.init_db()
    yield
    engine.dispose()                                     # luk forbindelsen igen


def opret(request_date=date(2026, 10, 15), requested_day=date(2027, 1, 15)):
    return service.create_case("EMS001", "Demo Pharma", "Test A", request_date, requested_day)


def test_opret_og_hent_sag():
    assert service.list_cases() == []
    case = opret()
    assert case == {"case_id": case["case_id"], "reference": "EMS001", "applicant": "Demo Pharma",
                    "medicine": "Test A", "request_date": "2026-10-15", "requested_day": "2027-01-15",
                    "application_date": None, "status": "awaiting_plan", "next_activity": "Tildel rådsmøde",
                    "deadline": None, "meeting_id": None, "caseworker": None, "overdue": False}
    assert service.get_case(case["case_id"]) == case


def test_uden_datoer_bruges_dags_dato_og_tidligste_dag_0():
    case = service.create_case("EMS002", "A", "B")
    assert case["request_date"] == date.today().isoformat()
    assert case["requested_day"] == (date.today() + timedelta(days=90)).isoformat()


def test_tekst_trimmes_og_tom_tekst_afvises():
    assert service.create_case("  EMS002 ", "A", "B")["reference"] == "EMS002"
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
    def fejl(**_):
        raise RuntimeError("simuleret fejl")
    monkeypatch.setattr(repo, "Outbox", fejl)
    with pytest.raises(RuntimeError):
        opret()
    assert service.list_cases() == []
    with repo.new_session() as db:
        assert repo.list_events(db) == []


def test_kalenderen_er_indlaest():
    meetings = service.list_meetings()
    assert len(meetings) == 24                                     # 12 i 2026 og 12 i 2027
    assert {"meeting_id": 13, "council_meeting_date": "2027-01-20", "application_day": "2026-09-16"} in meetings


def test_raadsmoede_overholder_90_dages_reglen():
    # Ønsket dag 0 er 15. januar (præcis 90 dage), men 13. januar ligger kun 88 dage efter
    # anmodningen 17. oktober. Sagen får derfor mødet 16. juni 2027 (ansøgningsdag 10. februar).
    case_id = opret(request_date=date(2026, 10, 17))["case_id"]
    assert service.assign_meeting(case_id)["meeting_id"] == JUNE_2027


def test_koordinatoren_kan_vaelge_et_senere_moede():
    case_id = opret()["case_id"]
    choices = service.meeting_choices(case_id)
    assert [m["meeting_id"] for m in choices] == [MAY_2027, JUNE_2027, 19, 20]
    assert [m["suggested"] for m in choices] == [True, False, False, False]
    case = service.assign_meeting(case_id, JUNE_2027)       # forslaget passer ikke, næste møde vælges
    assert case["meeting_id"] == JUNE_2027
    assert case["deadline"] == "2027-02-10"                   # ansøgningsdag for juni-mødet


def test_moede_uden_for_valgmulighederne_afvises():
    case_id = opret()["case_id"]
    with pytest.raises(ValueError):                           # marts 2027 bryder 90-dages-reglen -> 409
        service.assign_meeting(case_id, MARCH_2027)
    with pytest.raises(KeyError):                             # mødet findes ikke -> 404
        service.assign_meeting(case_id, 999)
    assert service.get_case(case_id)["status"] == "awaiting_plan"     # intet er gemt


def test_sagsbehandler_vaelges_sammen_med_raadsmoedet():
    first = service.create_case("EMS001", "Demo Pharma", "Test A", date(2026, 10, 15), date(2027, 1, 15))
    second = service.create_case("EMS002", "Demo Pharma", "Test B", date(2026, 10, 15), date(2027, 1, 15))
    assert service.assign_meeting(first["case_id"], caseworker="Mie")["caseworker"] == "Mie"
    workers = service.list_caseworkers()
    mie = next(w for w in workers if w["name"] == "Mie")
    assert (mie["cases"], mie["remaining_hours"], mie["suggested"]) == (1, 62, False)   # 95 % af 65 t
    brian = next(w for w in workers if w["name"] == "Brian")
    assert (brian["cases"], brian["remaining_hours"], brian["suggested"]) == (0, 0, True)   # færrest timer
    assert service.assign_meeting(second["case_id"])["caseworker"] == "Brian"   # uden navn: forslaget


def test_estimatet_stiger_ved_hver_supplering():
    # ML-modellen (ResourceEstimationService) bruges i appen: hver supplering koster ca. 15 timer ekstra.
    case_id = opret()["case_id"]
    service.assign_meeting(case_id)
    start = service.estimate_case(case_id)
    assert (start["estimated_hours"], start["remaining_hours"], start["phase"]) == (65, 62, "Ansøgning")
    assert start["supplements"] == 0
    assert start["preliminary"] is True                      # foreløbigt: sundhedsøkonomi m.m. kendes ikke endnu
    service.receive_application(case_id)
    service.validate_application(case_id, False)             # første supplering
    service.receive_application(case_id)
    service.validate_application(case_id, True)
    service.assess_application(case_id, False)               # anden supplering
    estimate = service.estimate_case(case_id)
    assert estimate["supplements"] == 2
    assert estimate["estimated_hours"] == 95                 # 65 + 2 x 15
    with pytest.raises(KeyError):
        service.estimate_case(999)


def test_forslag_efter_resterende_timer_ikke_antal_sager():
    # Mie har to sager, der næsten er færdige. Brian har én ny sag med det meste af arbejdet tilbage.
    # Efter antal sager ville Brian blive foreslået, efter estimerede timer er det Mie.
    workers = ["Brian", "Mie", "Mie", "Nicklas", "René", "Tobias"]
    for i, worker in enumerate(workers):
        case_id = service.create_case(f"EMS{i}", "A", "B", date(2026, 10, 15), date(2027, 1, 15))["case_id"]
        service.assign_meeting(case_id, caseworker=worker)
        if worker == "Mie":
            service.receive_application(case_id)
            service.validate_application(case_id, True)
            service.assess_application(case_id, True)       # klar til rådsmøde: 10 % tilbage
    load = {w["name"]: w for w in service.list_caseworkers()}
    assert load["Brian"]["cases"] == 1 and load["Mie"]["cases"] == 2
    assert load["Mie"]["remaining_hours"] < load["Brian"]["remaining_hours"]
    assert load["Mie"]["suggested"] is True


def test_timerne_ligger_op_til_raadsmoedet():
    # Sagen afventer ansøgning: 95 % af timerne er tilbage, og de fleste ligger i ugerne før rådsmødet.
    case_id = opret()["case_id"]
    service.assign_meeting(case_id)
    weeks = service.estimate_case(case_id)["weekly_hours"]
    assert round(sum(w["hours"] for w in weeks)) == 62
    assert max(weeks, key=lambda w: w["hours"]) in weeks[-3:]      # travlest lige før mødet
    assert weeks[0]["hours"] < weeks[-2]["hours"]


def test_timer_de_naeste_uger_pr_sagsbehandler():
    # En sag der lige er tildelt et møde langt ude, giver kun få timer de næste 4 uger.
    case_id = opret()["case_id"]
    service.assign_meeting(case_id, caseworker="Tobias")
    tobias = next(w for w in service.list_caseworkers() if w["name"] == "Tobias")
    assert 0 < tobias["hours_next_weeks"] < tobias["remaining_hours"] / 4


def test_ukendt_sagsbehandler_afvises():
    case_id = opret()["case_id"]
    with pytest.raises(ValueError):
        service.assign_meeting(case_id, caseworker="Ukendt")
    assert service.get_case(case_id)["status"] == "awaiting_plan"


def test_demosager_fordeles_paa_de_5_sagsbehandlere():
    service.seed_demo_cases()
    service.seed_demo_cases()                                 # kører kun én gang
    cases = service.list_cases()
    assert len(cases) == 6
    assert [w["cases"] for w in service.list_caseworkers()] == [2, 1, 1, 1, 1]   # Brian har flest
    assert {c["status"] for c in cases} == {"awaiting_application", "ready_for_validation",
                                            "awaiting_supplement", "under_assessment", "ready_for_meeting"}


def test_accepttesten():
    case_id = opret()["case_id"]
    with pytest.raises(ValueError):                       # ansøgning før processpor -> 409
        service.receive_application(case_id)
    case = service.assign_meeting(case_id)                # tildeles nærmest ønsket dag 0
    assert case["meeting_id"] == MAY_2027
    assert case["status"] == "awaiting_application"
    assert case["deadline"] == "2027-01-13"               # fristen er ansøgningsdagen

    case = service.receive_application(case_id)
    assert case["application_date"] == date.today().isoformat()
    assert case["deadline"] == "2027-05-19"               # nu er fristen rådsmødet
    assert service.validate_application(case_id, False)["status"] == "awaiting_supplement"
    with pytest.raises(ValueError):                       # direkte godkendelse -> 409
        service.validate_application(case_id, True)
    service.receive_application(case_id)
    case = service.validate_application(case_id, True)
    assert case["status"] == "under_assessment"
    assert case["next_activity"] == "Vurdér materiale"
    case = service.assess_application(case_id, True)      # trin 5: tilstrækkeligt til rådsmødet
    assert case["status"] == "ready_for_meeting"
    assert case["deadline"] == "2027-05-19"

    history = service.get_history(case_id)
    assert [e["event_type"] for e in history] == [
        "request_received", "meeting_assigned", "application_received", "supplement_requested",
        "application_received", "validation_approved", "assessment_approved"]

    # Worker-delen: én fejl og et vellykket genforsøg på samme hændelse.
    pending = repo.fetch_pending_outbox()
    assert len(pending) == 7
    first = pending[0]["event_id"]
    repo.record_delivery(first)                           # fejl
    result = repo.record_delivery(first, "GO-1")          # succes
    assert result == {"event_id": first, "delivery_status": "sent", "attempts": 2, "journal_reference": "GO-1"}
    assert service.get_case(case_id)["status"] == "ready_for_meeting"  # levering ændrer ikke sagen


def test_tre_fejl_giver_failed():
    opret()
    event_id = repo.fetch_pending_outbox()[0]["event_id"]
    for _ in range(3):
        result = repo.record_delivery(event_id)
    assert result["delivery_status"] == "failed"
    assert repo.fetch_pending_outbox() == []


def test_afsluttet_levering_kan_ikke_overskrives():
    opret()
    event_id = repo.fetch_pending_outbox()[0]["event_id"]
    repo.record_delivery(event_id, "GO-1")
    with pytest.raises(ValueError):                     # allerede sent
        repo.record_delivery(event_id)


def test_ukendt_levering():
    with pytest.raises(KeyError):
        repo.record_delivery(999)


def test_passeret_ansoegningsdag_giver_overskredet_frist():
    # Anmodning 1. august 2026 med ønsket dag 0 10. november: sagen får rådsmødet 17. marts 2027,
    # hvis ansøgningsdag 11. november 2026 er passeret uden ansøgning.
    case_id = opret(request_date=date(2026, 8, 1), requested_day=date(2026, 11, 10))["case_id"]
    case = service.assign_meeting(case_id)
    assert case["meeting_id"] == MARCH_2027
    assert case["deadline"] == "2026-11-11"
    assert case["overdue"] is True
    assert case["status"] == "awaiting_application"      # markeringen ændrer ikke status


def test_oensket_dag_0_skal_vaere_mindst_3_maaneder_efter_anmodningen():
    with pytest.raises(ValueError):                       # kun 2 måneder -> 409
        opret(request_date=date(2026, 12, 15), requested_day=date(2027, 2, 15))
