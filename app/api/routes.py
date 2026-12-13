from fastapi import APIRouter, HTTPException
from app import service
from app.api.schemas import (
    CaseCreate,
    ApplicationValidation,
    MeetingAssignment,
    Case,
    Meeting,
    Event
)

router = APIRouter()

@router.post("/sager", response_model=Case, status_code=201)
def create_case(data: CaseCreate):
    try:
        return service.create_case(
            reference=data.reference,
            applicant=data.applicant,
            medicine=data.medicine,
            application_date=data.application_date
        )
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/sager", response_model=list[Case])
def list_cases():
    return service.list_cases()

@router.get("/sager/{id}", response_model=Case)
def get_case(id: int):
    try:
        return service.get_case(case_id=id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/raadsmoeder", response_model=list[Meeting])
def list_meetings():
    return service.list_meetings()

@router.post("/sager/{id}/ansoegning", response_model=Case)
def receive_application(id: int):
    try:
        return service.receive_application(case_id=id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.post("/sager/{id}/validering", response_model=Case)
def validate_application(id: int, data: ApplicationValidation):
    try:
        return service.validate_application(
            case_id=id,
            approved=data.approved
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.post("/sager/{id}/raadsmoede", response_model=Case)
def assign_meeting(id: int, data: MeetingAssignment):
    try:
        return service.assign_meeting(
            case_id=id,
            meeting_id=data.meeting_id
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.get("/sager/{id}/historik", response_model=list[Event])
def get_history(id: int):
    try:
        return service.get_history(case_id=id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))