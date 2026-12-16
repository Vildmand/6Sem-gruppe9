# Kort fortalt: Systemets indgang udefra. Filen bestemmer, hvilke adresser hjemmesiden og
# ansøgerportalen kan kalde, fx opret sag eller tildel rådsmøde, og sender opgaven videre til
# servicelaget.

from fastapi import APIRouter, HTTPException

from app import service
from app.api.schemas import (
    ApplicationValidation,
    Case,
    CaseCreate,
    Caseworker,
    Estimate,
    Event,
    Meeting,
    MeetingChoice,
    MeetingOption,
)

# Opretter en router, som samler API'ets endpoints.
# Routeren registreres i main.py, så routing og
# initialisering holdes adskilt (Separation of Concerns).
router = APIRouter()


# ---------- Oprettelse af sager ----------


# POST-endpoint til oprettelse af en ny lægemiddelsag.
# CaseCreate validerer input, mens Case definerer svarets struktur.
# Ved succes returneres HTTP 201 Created.
@router.post("/sager", response_model=Case, status_code=201)
def create_case(data: CaseCreate):
    try:
        # Videresender de validerede oplysninger til servicelaget.
        # API-laget håndterer ikke selv forretningslogikken
        # eller databaseadgangen (Thin Controller).
        return service.create_case(
            reference=data.reference,
            applicant=data.applicant,
            medicine=data.medicine,
            request_date=data.request_date,
            requested_day=data.requested_day
        )
    except ValueError as e:
        # Afviser eksempelvis en dublet med HTTP 409 Conflict.
        raise HTTPException(status_code=409, detail=str(e))


# ---------- Hentning af sager og rådsmøder ----------


# GET-endpoint, der returnerer alle lægemiddelsager.
# list[Case] betyder, at svaret er en liste af sagsobjekter.
@router.get("/sager", response_model=list[Case])
def list_cases():
    return service.list_cases()


# Henter en bestemt sag ud fra dens ID.
# {id} er en path parameter, som identificerer ressourcen.
@router.get("/sager/{id}", response_model=Case)
def get_case(id: int):
    try:
        return service.get_case(case_id=id)
    except KeyError as e:
        # Hvis sagen ikke eksisterer, returneres HTTP 404 Not Found.
        # e.args[0] giver den rene tekst; str(e) på en KeyError tilføjer citationstegn.
        raise HTTPException(status_code=404, detail=e.args[0])


# Henter alle tilgængelige rådsmøder.
# Frontend kan bruge oplysningerne til at vise mulige rådsmøder.
@router.get("/raadsmoeder", response_model=list[Meeting])
def list_meetings():
    return service.list_meetings()


# ---------- Sagsbehandling og statusovergange ----------
# Disse endpoints igangsætter handlinger, der ændrer sagens
# tilstand (State Transitions).
# Domænelaget afgør, om handlingerne er forretningsmæssigt tilladt.


# Registrerer modtagelsen af en ansøgning eller et supplement.
# Der kræves kun et sags-ID og derfor ingen request body.
@router.post("/sager/{id}/ansoegning", response_model=Case)
def receive_application(id: int):
    try:
        return service.receive_application(case_id=id)
    except KeyError as e:
        # Sagen eksisterer ikke.
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        # Handlingen er i konflikt med sagens aktuelle tilstand.
        raise HTTPException(status_code=409, detail=str(e))


# Validerer det modtagne ansøgningsmateriale.
# Kombinerer en path parameter (id) med en request body (data).
@router.post("/sager/{id}/validering", response_model=Case)
def validate_application(id: int, data: ApplicationValidation):
    try:
        # Pydantic validerer datatypen for approved.
        # Servicelaget og domænelaget håndterer forretningsreglerne
        # og bestemmer sagens efterfølgende status.
        return service.validate_application(
            case_id=id,
            approved=data.approved
        )
    except KeyError as e:
        # Sagen eksisterer ikke.
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        # Validering er ikke tilladt i sagens nuværende tilstand.
        raise HTTPException(status_code=409, detail=str(e))


# Sagsbehandlerne med antal sager lige nu, så koordinatoren kan se hvem der har flest.
@router.get("/sagsbehandlere", response_model=list[Caseworker])
def list_caseworkers():
    return service.list_caseworkers()


# Trin 5: sagsbehandleren vurderer, om materialet er tilstrækkeligt til rådsmødet.
# Samme body som teknisk validering: approved = true/false.
@router.post("/sager/{id}/vurdering", response_model=Case)
def assess_application(id: int, data: ApplicationValidation):
    try:
        return service.assess_application(case_id=id, approved=data.approved)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        # Sagen er ikke i trin 5.
        raise HTTPException(status_code=409, detail=str(e))


# De rådsmøder koordinatoren kan vælge for sagen i trin 2:
# systemets forslag (suggested=true) og de næste møder efter det.
@router.get("/sager/{id}/raadsmoeder", response_model=list[MeetingOption])
def meeting_choices(id: int):
    try:
        return service.meeting_choices(case_id=id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        # Intet møde i kalenderen, som sagen kan nå.
        raise HTTPException(status_code=409, detail=str(e))


# Tildeler sagen et rådsmøde. Body er valgfri: uden meeting_id bruges
# systemets forslag, ellers det møde koordinatoren har valgt.
@router.post("/sager/{id}/raadsmoede", response_model=Case)
def assign_meeting(id: int, data: MeetingChoice | None = None):
    try:
        # Servicelaget koordinerer tildelingen, mens domænelaget
        # afgør hvilke møder der må vælges (90-dages-reglen).
        data = data or MeetingChoice()
        return service.assign_meeting(case_id=id, meeting_id=data.meeting_id, caseworker=data.caseworker)
    except KeyError as e:
        # Sagen eller mødet eksisterer ikke.
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        # Mødet kan ikke vælges, eller tildelingen strider mod en anden regel.
        raise HTTPException(status_code=409, detail=str(e))


# ML-modellens estimat af sagens ressourcebehov (domain service i app/domain/estimation.py).
@router.get("/sager/{id}/estimat", response_model=Estimate)
def estimate_case(id: int):
    try:
        return service.estimate_case(case_id=id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=e.args[0])


# ---------- Historik og sporbarhed ----------


# Henter alle registrerede hændelser for en bestemt sag.
# Hændelserne (Domain Events) beskriver, hvad der er sket
# med sagen gennem dens livscyklus.
# Historikken understøtter sporbarhed i sagsbehandlingen.
@router.get("/sager/{id}/historik", response_model=list[Event])
def get_history(id: int):
    try:
        return service.get_history(case_id=id)
    except KeyError as e:
        # Sagen eksisterer ikke.
        raise HTTPException(status_code=404, detail=e.args[0])
