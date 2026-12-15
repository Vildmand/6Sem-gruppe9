from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

# Genanvendelig datatype, der fjerner overflødige mellemrum i starten og slutningen
# af en tekst og sikrer, at teksten ikke er tom.
NonEmptyString = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1)
]


# ---------- Request-modeller (indgående data) ----------
# Definerer og validerer de data, som frontend og eksterne
# systemer sender til API'et gennem HTTP-requests.


class CaseCreate(BaseModel):
    # De nødvendige oplysninger til oprettelse af en sag.
    reference: NonEmptyString
    applicant: NonEmptyString
    medicine: NonEmptyString

    # Anmodningsdatoen er valgfri. Uden den bruges dags dato.
    request_date: date | None = None


class ApplicationValidation(BaseModel):
    # Angiver, om ansøgningsmaterialet er godkendt.
    # True = godkendt, False = ikke godkendt.
    approved: bool


class MeetingAssignment(BaseModel):
    # Identificerer det rådsmøde, som sagen skal tilknyttes.
    meeting_id: int


# ---------- Response-modeller (udgående data) ----------
# Definerer strukturen på de data, som API'et returnerer.
# Modellerne fungerer som DTO'er (Data Transfer Objects)
# og følger gruppens fælles API-kontrakt.


class Case(BaseModel):
    # Den samlede repræsentation af en lægemiddelsag.
    case_id: int
    reference: str
    applicant: str
    medicine: str
    request_date: date

    # Dagen ansøgningen blev modtaget (None indtil trin 3).
    application_date: date | None

    # Oplysninger om sagens aktuelle tilstand,
    # som håndteres af den underliggende forretningslogik.
    status: str
    next_activity: str
    deadline: date | None

    # Kan være None, hvis sagen endnu ikke er
    # blevet tilknyttet et rådsmøde.
    meeting_id: int | None

    # Tidligste rådsmøde: 90 dage til ansøgningsdagen og derefter 18 uger (domænereglen).
    earliest_meeting_date: date

    # True hvis fristen er passeret (domænereglen timeline.is_overdue).
    # Ændrer ikke status, det er kun en markering til koordinatoren.
    overdue: bool


class Meeting(BaseModel):
    # Repræsenterer et rådsmøde med ID og mødedato.
    meeting_id: int
    council_meeting_date: date

    # Fast ansøgningsdag (dag 0): 18 uger før rådsmødet.
    application_day: date


class Event(BaseModel):
    # Repræsenterer en hændelse i sagens historik.
    event_id: int
    case_id: int
    event_type: str

    # Tidspunktet for registreringen af hændelsen.
    created_at: datetime
