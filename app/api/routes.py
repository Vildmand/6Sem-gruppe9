from fastapi import APIRouter, HTTPException

from app import service
from app.api.schemas import ApplicationValidation, Case, CaseCreate, Event, Meeting, MeetingAssignment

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
            application_date=data.application_date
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


# Tildeler et rådsmøde til en bestemt lægemiddelsag.
# MeetingAssignment validerer det modtagne meeting_id.
@router.post("/sager/{id}/raadsmoede", response_model=Case)
def assign_meeting(id: int, data: MeetingAssignment):
    try:
        # Servicelaget koordinerer tildelingen, mens domænelaget
        # håndhæver reglerne for, hvornår et rådsmøde må tildeles.
        return service.assign_meeting(
            case_id=id,
            meeting_id=data.meeting_id
        )
    except KeyError as e:
        # Sagen eller rådsmødet eksisterer ikke.
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        # Tildelingen strider mod en forretningsregel.
        raise HTTPException(status_code=409, detail=str(e))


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
