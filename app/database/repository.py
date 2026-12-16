# Kort fortalt: Systemets arkiv. Det er det eneste sted, hvor oplysninger hentes fra og gemmes i
# databasen.
#
# Repository: den eneste fil der taler med databasen.
# service.py og worker.py kalder funktionerne her i stedet for at skrive SQL selv.
import os

from sqlalchemy import create_engine, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import Base, Case, Event, Meeting, Outbox
from app.domain.timeline import application_day, council_meetings

# Adressen på databasen læses fra miljøvariablen DATABASE_URL (sættes i compose.yaml).
# Uden variablen bruges en lokal SQLite-fil, så man kan teste i VS Code uden Docker.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./medicinraadet.db")
engine = create_engine(DATABASE_URL)

# Årene hvis rådsmøder indlæses ved opstart (kalenderen ligger i domænet).
# 2026 er med, så sager med et passeret rådsmøde kan vises som overskredne.
MEETING_YEARS = (2026, 2027)


def init_db():
    """Opret tabellerne (hvis de mangler) og indlæs rådsmøderne for 2026 og 2027. Kaldes ved opstart."""
    Base.metadata.create_all(engine)
    with new_session() as db:
        if db.query(Meeting).first() is None:
            db.add_all(Meeting(council_meeting_date=d) for year in MEETING_YEARS for d in council_meetings(year))
            db.commit()


def new_session():
    """En ny databaseforbindelse. Bruges med 'with', så den lukkes bagefter.
    Lukkes den uden commit(), bliver alt rullet tilbage."""
    return Session(engine, expire_on_commit=False)


# ---------- Læsning ----------

def get_case(db, case_id):
    """Hent én sag. Ukendt sag giver KeyError (API'et laver den om til 404)."""
    case = db.get(Case, case_id)
    if case is None:
        raise KeyError("Sagen findes ikke")
    return case


def get_meeting(db, meeting_id):
    """Hent ét rådsmøde. Ukendt møde giver KeyError (404)."""
    meeting = db.get(Meeting, meeting_id)
    if meeting is None:
        raise KeyError("Rådsmødet findes ikke")
    return meeting


def reference_exists(db, reference):
    """True hvis en sag med samme reference allerede findes (dublet)."""
    return db.query(Case).filter(Case.reference == reference).first() is not None


def list_cases(db):
    return db.query(Case).order_by(Case.case_id).all()


def caseworker_counts(db):
    """Antal sager pr. sagsbehandler, fx {"Brian": 2, "Mie": 1}. Sager uden sagsbehandler tælles ikke."""
    rows = db.query(Case.caseworker, func.count()).filter(Case.caseworker.isnot(None)).group_by(Case.caseworker)
    return dict(rows.all())


def count_events(db, case_id, event_type):
    """Antal hændelser af en bestemt type på sagen, fx hvor mange gange der er bedt om supplement."""
    return db.query(Event).filter(Event.case_id == case_id, Event.event_type == event_type).count()


def list_meetings(db):
    return db.query(Meeting).order_by(Meeting.council_meeting_date).all()


def list_events(db, case_id=None):
    """Hændelser sorteret efter event_id, ældste først. Uden case_id: alle hændelser."""
    query = db.query(Event).order_by(Event.event_id)
    if case_id is not None:
        query = query.filter(Event.case_id == case_id)
    return query.all()


# ---------- Skrivning: sag + hændelse + outbox i ÉN transaktion ----------

def save_change(db, case, event_type):
    """Gem sagen, én hændelse og én outbox-række samlet.
    flush() sender ændringerne til databasen (så vi får id'er), men først commit()
    gør dem permanente. Fejler noget før commit, rulles alle tre skrivninger tilbage."""
    db.add(case)
    try:
        db.flush()                                # nu har sagen et case_id
    except IntegrityError:
        # Databasen afviser en dublet på reference (UNIQUE). Det kan ske, hvis to
        # oprettelser kommer samtidig og begge når forbi tjekket i service.py.
        db.rollback()
        raise ValueError("Referencen findes allerede")
    event = Event(case_id=case.case_id, event_type=event_type)
    db.add(event)
    db.flush()                                    # nu har hændelsen et event_id
    db.add(Outbox(event_id=event.event_id))       # starter som pending, 0 forsøg, ingen journalreference
    db.commit()


# ---------- Til workeren (journalisering i GetOrganized) ----------

def fetch_pending_outbox():
    """Alle hændelser hvis outbox-række stadig er 'pending', som Event-dicts."""
    with new_session() as db:
        rows = (db.query(Event)
                .join(Outbox, Outbox.event_id == Event.event_id)
                .filter(Outbox.delivery_status == "pending")
                .order_by(Event.event_id)
                .all())
        return [event_to_dict(e) for e in rows]


def record_delivery(event_id, journal_reference=None):
    """Registrér ét leveringsforsøg. Med journal_reference = succes, uden = fejl.
    Efter tredje mislykkede forsøg sættes 'failed'. Sagens status røres aldrig."""
    with new_session() as db:
        outbox = db.get(Outbox, event_id)
        if outbox is None:
            raise KeyError("Hændelsen findes ikke i outbox")
        if outbox.delivery_status != "pending":
            raise ValueError("Leveringen er allerede afsluttet")   # sent/failed røres ikke igen
        outbox.attempts += 1
        if journal_reference:
            outbox.delivery_status = "sent"
            outbox.journal_reference = journal_reference
        elif outbox.attempts >= 3:
            outbox.delivery_status = "failed"
        db.commit()
        return {"event_id": outbox.event_id, "delivery_status": outbox.delivery_status,
                "attempts": outbox.attempts, "journal_reference": outbox.journal_reference}


# ---------- Fra databaserække til JSON-venlig dict (samme felter som kontrakten) ----------

def _iso(value):
    """Dato -> "YYYY-MM-DD" (eller None)."""
    return value.isoformat() if value else None


def case_to_dict(case):
    return {"case_id": case.case_id, "reference": case.reference, "applicant": case.applicant,
            "medicine": case.medicine, "request_date": _iso(case.request_date),
            "requested_day": _iso(case.requested_day),
            "application_date": _iso(case.application_date),
            "status": case.status, "next_activity": case.next_activity,
            "deadline": _iso(case.deadline), "meeting_id": case.meeting_id, "caseworker": case.caseworker}


def meeting_to_dict(meeting):
    return {"meeting_id": meeting.meeting_id, "council_meeting_date": _iso(meeting.council_meeting_date),
            "application_day": _iso(application_day(meeting.council_meeting_date))}


def event_to_dict(event):
    return {"event_id": event.event_id, "case_id": event.case_id, "event_type": event.event_type,
            "created_at": event.created_at.strftime("%Y-%m-%dT%H:%M:%SZ")}   # Z = UTC
