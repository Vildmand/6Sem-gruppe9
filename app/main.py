# Kort fortalt: Startpunktet for API'et. Filen samler programmet, gør databasen klar og tillader, at
# hjemmesiden må tale med API'et.

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import service
from app.api.routes import router
from app.database.repository import init_db


# Lifespan styrer applikationens opstart og nedlukning.
@asynccontextmanager
async def lifespan(app: FastAPI):

    # Initialiserer databasen, opretter manglende tabeller
    # og indlæser testdata, inden API'et modtager forespørgsler.
    init_db()

    # Med DEMO_DATA=1 (sat i compose.yaml) oprettes 6 demosager fordelt på sagsbehandlerne.
    if os.getenv("DEMO_DATA") == "1":
        service.seed_demo_cases()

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
# Tillader kommunikation mellem frontend og API
# på tværs af forskellige origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)

# Registrerer alle endpoints fra routes.py.
app.include_router(router)
