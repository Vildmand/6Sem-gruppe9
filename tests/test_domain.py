# Tests af domænet (case.py og timeline.py). Kør med: pytest
# Ingen database eller API, kun ren Python, så de er hurtige.
from datetime import date

import pytest

from app.domain import case, timeline


def test_hele_forloebet_fra_accepttesten():
    # anmodning -> ansøgning -> afvist -> supplement -> godkendt -> møde
    status = case.START_STATUS
    status = case.next_status(status, "application_received")
    assert status == "ready_for_validation"
    status = case.next_status(status, case.validation_event(approved=False))
    assert status == "awaiting_supplement"
    status = case.next_status(status, "application_received")
    assert status == "ready_for_validation"
    status = case.next_status(status, case.validation_event(approved=True))
    assert status == "under_assessment"
    status = case.next_status(status, "meeting_assigned")
    assert status == "meeting_scheduled"


# Alle kombinationer der IKKE står i TRANSITIONS skal give ValueError.
ALL_EVENTS = ["application_received", "supplement_requested", "validation_approved", "meeting_assigned"]
ILLEGAL = [(s, e) for s in case.STATUSES for e in ALL_EVENTS if (s, e) not in case.TRANSITIONS]


@pytest.mark.parametrize("status, event_type", ILLEGAL)
def test_ulovlige_overgange_giver_valueerror(status, event_type):
    with pytest.raises(ValueError):
        case.next_status(status, event_type)


def test_direkte_godkendelse_fra_awaiting_supplement_afvises():
    with pytest.raises(ValueError):
        case.next_status("awaiting_supplement", "validation_approved")


@pytest.mark.parametrize("status, activity, expected_deadline", [
    ("awaiting_application", "Indsend ansøgning", date(2027, 1, 15)),
    ("ready_for_validation", "Validér materiale", None),
    ("awaiting_supplement", "Indsend supplement", None),
    ("under_assessment", "Vælg rådsmøde", None),
    ("meeting_scheduled", "Forbered rådsmøde", date(2027, 5, 21)),
])
def test_naeste_aktivitet_og_frist(status, activity, expected_deadline):
    assert timeline.next_activity(status) == activity
    assert timeline.deadline(status, date(2027, 1, 15), date(2027, 5, 21)) == expected_deadline


def test_overskredet_frist():
    assert timeline.is_overdue(date(2027, 1, 15), today=date(2027, 1, 16)) is True
    assert timeline.is_overdue(date(2027, 1, 15), today=date(2027, 1, 15)) is False
    assert timeline.is_overdue(None) is False
