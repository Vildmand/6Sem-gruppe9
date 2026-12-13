from datetime import date, datetime
from pydantic import BaseModel, StringConstraints
from typing import Annotated


NonEmptyString = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1)
]


class CaseCreate(BaseModel):
    reference: NonEmptyString
    applicant: NonEmptyString
    medicine: NonEmptyString
    application_date: date | None = None

class ApplicationValidation(BaseModel):
    approved: bool

class MeetingAssignment(BaseModel):
    meeting_id: int

class Case(BaseModel):
    case_id: int
    reference: str
    applicant: str
    medicine: str
    application_date: date | None
    status: str
    next_activity: str
    deadline: date | None
    meeting_id: int | None

class Meeting(BaseModel):
    meeting_id: int
    council_meeting_date: date

class Event(BaseModel):
    event_id: int
    case_id: int
    event_type: str
    created_at: datetime