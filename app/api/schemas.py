# Kort fortalt: Beskriver, hvordan de oplysninger, der sendes ind i og ud af systemet, skal se ud, og
# afviser fx tomme felter.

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

    # Ansøgerens ønskede dag 0 (ansøgningsdag). Medicinrådet retter den til nærmeste rådsmøde.
    requested_day: date | None = None


class MeetingChoice(BaseModel):
    # Det rådsmøde og den sagsbehandler koordinatoren vælger i trin 2.
    # Udelades de, bruges systemets forslag.
    meeting_id: int | None = None
    caseworker: str | None = None


class ApplicationValidation(BaseModel):
    # Angiver, om ansøgningsmaterialet er godkendt.
    # True = godkendt, False = ikke godkendt.
    approved: bool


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
    requested_day: date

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

    # Sagsbehandleren, None indtil trin 2.
    caseworker: str | None

    # True hvis fristen er passeret (domænereglen timeline.is_overdue).
    # Ændrer ikke status, det er kun en markering til koordinatoren.
    overdue: bool


class Meeting(BaseModel):
    # Repræsenterer et rådsmøde med ID og mødedato.
    meeting_id: int
    council_meeting_date: date

    # Fast ansøgningsdag (dag 0): 18 uger før rådsmødet.
    application_day: date


class MeetingOption(Meeting):
    # Et møde koordinatoren kan vælge. True for forslaget (tættest på ønsket dag 0).
    suggested: bool


class Caseworker(BaseModel):
    # En sagsbehandler med antal sager og resterende estimerede timer (ML-modellen).
    # suggested = færrest resterende timer.
    # hours_next_weeks = estimerede timer de næste 4 uger, så man kan se hvem der snart får travlt.
    name: str
    cases: int
    remaining_hours: int
    hours_next_weeks: int
    suggested: bool


class WeekHours(BaseModel):
    # Estimerede timer i én kalenderuge (week = ugens mandag).
    week: date
    hours: float


class Estimate(BaseModel):
    # ML-modellens estimat for én sag (ResourceEstimationService).
    # preliminary = True, når ikke alle modellens oplysninger er kendt endnu.
    case_id: int
    supplements: int
    estimated_hours: int
    remaining_hours: int
    phase: str
    weekly_hours: list[WeekHours]
    preliminary: bool


class Event(BaseModel):
    # Repræsenterer en hændelse i sagens historik.
    event_id: int
    case_id: int
    event_type: str

    # Tidspunktet for registreringen af hændelsen.
    created_at: datetime
