from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.routes import router
from app.database.repository import init_db


# Lifespan styrer applikationens opstart og nedlukning.
@asynccontextmanager
async def lifespan(app: FastAPI):

    # Initialiserer databasen, opretter manglende tabeller
    # og indlæser testdata, inden API'et modtager forespørgsler.
    init_db()

    # Applikationen overgår til normal drift.
    # Eventuel nedlukningslogik placeres efter yield.
    yield


# Opretter FastAPI-applikationen og konfigurerer dens metadata.
# Disse oplysninger vises automatisk i Swagger UI.
app = FastAPI(
    title="Medicinrådet API",
    description="MVP til digital sagskoordinering",
    version="1.0.0",
    lifespan=lifespan
)


# Registrerer alle endpoints fra routes.py.
app.include_router(router)