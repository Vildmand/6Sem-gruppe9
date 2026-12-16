# Kort fortalt: Beskriver databasens tabeller: sager, rådsmøder, hændelser og køen af hændelser, der
# venter på at blive journaliseret.
#
# Tabellerne i databasen, beskrevet med SQLAlchemy.
# Hver klasse er én tabel, og hver Column er én kolonne. Alle ID'er er heltal.
from datetime import datetime, timezone

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base

# Base er "forælderen" som alle tabeller arver fra. Base.metadata kender alle tabeller.
Base = declarative_base()


def utc_now():
    """Tidspunktet lige nu i UTC (gemmes uden tidszone, men er altid UTC)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Meeting(Base):
    """Et rådsmøde som en sag kan tilknyttes."""
    __tablename__ = "meetings"
    meeting_id = Column(Integer, primary_key=True)
    council_meeting_date = Column(Date, nullable=False)


class Case(Base):
    """En sag. Felterne er de samme som Case-JSON'en i kontrakten."""
    __tablename__ = "cases"
    case_id = Column(Integer, primary_key=True)
    reference = Column(String, unique=True, nullable=False)   # fx "EMS001", må ikke findes to gange
    applicant = Column(String, nullable=False)
    medicine = Column(String, nullable=False)
    request_date = Column(Date, nullable=False)               # anmodningsdato (fra ansøgerportalen)
    requested_day = Column(Date, nullable=False)              # ansøgerens ønskede dag 0 (fra anmodningen)
    application_date = Column(Date, nullable=True)            # dagen ansøgningen blev modtaget
    status = Column(String, nullable=False)
    next_activity = Column(String, nullable=False)
    deadline = Column(Date, nullable=True)
    meeting_id = Column(Integer, ForeignKey("meetings.meeting_id"), nullable=True)
    caseworker = Column(String, nullable=True)                # sagsbehandler, tildeles i trin 2


class Event(Base):
    """En hændelse i sagens historik, fx request_received eller meeting_assigned."""
    __tablename__ = "events"
    event_id = Column(Integer, primary_key=True)
    case_id = Column(Integer, ForeignKey("cases.case_id"), nullable=False)
    event_type = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class Outbox(Base):
    """Én række pr. hændelse, der skal journaliseres i GetOrganized af workeren."""
    __tablename__ = "outbox"
    event_id = Column(Integer, ForeignKey("events.event_id"), primary_key=True)
    delivery_status = Column(String, nullable=False, default="pending")   # pending, sent eller failed
    attempts = Column(Integer, nullable=False, default=0)
    journal_reference = Column(String, nullable=True)
