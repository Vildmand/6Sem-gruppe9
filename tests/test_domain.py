# Kort fortalt: Automatiske tests af sagens spilleregler og kalender.
#
# Tests af domænet (case.py og timeline.py). Kør med: pytest
# Ingen database eller API, kun ren Python, så de er hurtige.
from datetime import date, timedelta

import pytest

from app.domain import case, timeline
from app.domain.case import STATUSES
from app.domain.estimation import CURRENT_PHASE, PHASES, ResourceEstimationService


def test_hele_forloebet_i_6_trin():
    # anmodning -> rådsmøde valgt -> ansøgning -> afvist -> supplement -> godkendt -> vurderet
    status = case.START_STATUS
    assert status == "awaiting_plan"
    status = case.next_status(status, "meeting_assigned")
    assert status == "awaiting_application"
    status = case.next_status(status, "application_received")
    assert status == "ready_for_validation"
    status = case.next_status(status, case.validation_event(approved=False))
    assert status == "awaiting_supplement"
    status = case.next_status(status, "application_received")
    assert status == "ready_for_validation"
    status = case.next_status(status, case.validation_event(approved=True))
    assert status == "under_assessment"
    assert case.next_status(status, case.assessment_event(approved=False)) == "awaiting_supplement"
    status = case.next_status(status, case.assessment_event(approved=True))
    assert status == "ready_for_meeting"


# Alle kombinationer der IKKE står i TRANSITIONS skal give ValueError.
ALL_EVENTS = ["meeting_assigned", "application_received", "supplement_requested", "validation_approved",
              "assessment_approved"]
ILLEGAL = [(s, e) for s in case.STATUSES for e in ALL_EVENTS if (s, e) not in case.TRANSITIONS]


@pytest.mark.parametrize("status, event_type", ILLEGAL)
def test_ulovlige_overgange_giver_valueerror(status, event_type):
    with pytest.raises(ValueError):
        case.next_status(status, event_type)


@pytest.mark.parametrize("status, activity, expected_deadline", [
    ("awaiting_plan", "Tildel rådsmøde", None),
    ("awaiting_application", "Indsend ansøgning", date(2026, 9, 16)),      # ansøgningsdagen
    ("ready_for_validation", "Validér materiale", date(2027, 1, 20)),
    ("awaiting_supplement", "Indsend supplement", date(2027, 1, 20)),
    ("under_assessment", "Vurdér materiale", date(2027, 1, 20)),
    ("ready_for_meeting", "Klar til rådsmøde", date(2027, 1, 20)),
])
def test_naeste_aktivitet_og_frist(status, activity, expected_deadline):
    assert timeline.next_activity(status) == activity
    assert timeline.deadline(status, date(2027, 1, 20)) == expected_deadline


def test_forslag_til_sagsbehandler_er_den_med_faerrest_sager():
    assert case.suggest_caseworker({}) == "Brian"                                  # alle har 0: den første
    assert case.suggest_caseworker({"Brian": 2, "Mie": 1, "Nicklas": 1, "René": 1}) == "Tobias"


def test_overskredet_frist():
    assert timeline.is_overdue(date(2027, 1, 15), today=date(2027, 1, 16)) is True
    assert timeline.is_overdue(date(2027, 1, 15), today=date(2027, 1, 15)) is False
    assert timeline.is_overdue(None) is False


def test_ansoegningsdag_er_18_uger_foer_raadsmoedet():
    assert timeline.application_day(date(2027, 1, 20)) == date(2026, 9, 16)


def test_raadsmoede_tildeles_naermest_oensket_dag_0():
    meetings = timeline.council_meetings(2026) + timeline.council_meetings(2027)
    # Ønsket dag 0 15. januar rettes til mødet 19. maj 2027 (ansøgningsdag 13. januar).
    assert timeline.assign_meeting_date(date(2026, 10, 15), date(2027, 1, 15), meetings) == date(2027, 5, 19)
    # Én dag senere anmodning: 13. januar er kun 89 dage efter, så næste møde (ansøgningsdag 10. februar).
    assert timeline.assign_meeting_date(date(2026, 10, 16), date(2027, 1, 15), meetings) == date(2027, 6, 16)
    with pytest.raises(ValueError):                                           # intet møde i kalenderen
        timeline.assign_meeting_date(date(2026, 10, 15), date(2027, 1, 15), [date(2026, 1, 21)])


def test_koordinatoren_kan_vaelge_forslaget_eller_de_naeste_moeder():
    meetings = timeline.council_meetings(2026) + timeline.council_meetings(2027)
    choices = timeline.meeting_choices(date(2026, 10, 15), date(2027, 1, 15), meetings)
    # Forslaget først (19. maj), derefter de næste 3 møder i kalenderen (ingen i juli).
    assert choices == [date(2027, 5, 19), date(2027, 6, 16), date(2027, 8, 18), date(2027, 9, 1)]


def test_uden_oensket_dag_0_bruges_den_tidligste():
    assert timeline.default_requested_day(date(2026, 10, 15)) == date(2027, 1, 13)      # 90 dage efter


def test_raadsmoedekalender_2027():
    meetings = timeline.council_meetings(2027)
    assert meetings[0] == date(2027, 1, 20)                                  # første møde
    assert len(meetings) == 12                                               # 11 måneder + ekstra i september
    assert all(d.weekday() == 2 for d in meetings)                           # alle er onsdage
    assert not any(d.month == 7 for d in meetings)                           # intet i juli
    assert sum(d.month == 9 for d in meetings) == 2                          # to i september


# ---------- ResourceEstimationService (ML-modellens estimat) ----------
# En fast testmodel, så testene ikke afhænger af den trænede fil.
TEST_MODEL = {"intercept": 40, "coefficients": {"supplements": 15, "health_economic_model": 35,
                                                "expert_committee_meeting_2": 25},
              "share": {"supplements": 0.5, "health_economic_model": 0.5, "expert_committee_meeting_2": 0.2}}


def test_estimat_med_alle_oplysninger():
    service = ResourceEstimationService(TEST_MODEL)
    assert service.estimate(1, 1, 0) == {"hours": 90, "preliminary": False}      # 40 + 15 + 35


def test_estimat_med_manglende_oplysninger_er_foreloebigt():
    service = ResourceEstimationService(TEST_MODEL)
    assert service.estimate(0) == {"hours": 62, "preliminary": True}             # 40 + 0,5 x 35 + 0,2 x 25
    with pytest.raises(ValueError):
        service.estimate(-1)


def test_resterende_timer_foelger_status():
    service = ResourceEstimationService(TEST_MODEL)
    assert service.remaining(100, "awaiting_plan") == 100
    assert service.remaining(100, "awaiting_application") == 95
    assert service.remaining(100, "under_assessment") == 80          # vurderingen er det tunge trin
    assert service.remaining(100, "ready_for_meeting") == 10


def test_trinfordelingen_summer_til_hele_sagen():
    assert round(sum(share for _, share in PHASES), 2) == 1.0
    assert set(CURRENT_PHASE) == set(STATUSES)


MEETING = date(2027, 6, 16)                       # rådsmøde, ansøgningsdag 10. feb. 2027
TODAY = date(2026, 12, 16)


def test_ugeplan_summer_til_resterende_timer():
    service = ResourceEstimationService(TEST_MODEL)
    for status in STATUSES:
        plan = service.weekly_plan(100, status, MEETING, TODAY)
        assert round(sum(plan.values())) == service.remaining(100, status)
        assert all(week.weekday() == 0 and week >= date(2026, 12, 14) for week in plan)   # mandage fra nu


def test_vurderingen_stiger_frem_mod_raadsmoedet():
    plan = ResourceEstimationService(TEST_MODEL).weekly_plan(100, "awaiting_application", MEETING, TODAY)
    last_90_days = sum(h for week, h in plan.items() if week >= MEETING - timedelta(days=90))
    assert last_90_days >= 75                                         # vurdering + rådsmøde
    assessment = [h for week, h in plan.items() if MEETING - timedelta(days=90) <= week < date(2027, 6, 7)]
    assert assessment == sorted(assessment)                           # hver uge mindst lige så travl som ugen før


def test_ugeplan_uden_raadsmoede_og_efter_fristen():
    service = ResourceEstimationService(TEST_MODEL)
    assert service.weekly_plan(100, "awaiting_plan", None, TODAY) == {date(2026, 12, 14): 5}   # kun processpor
    late = service.weekly_plan(100, "ready_for_meeting", date(2026, 12, 2), TODAY)
    assert late == {date(2026, 12, 14): 10}                           # passeret vindue: denne uge


def test_den_traenede_model_kan_indlaeses():
    assert ResourceEstimationService().estimate(0, 0, 0)["hours"] > 0
