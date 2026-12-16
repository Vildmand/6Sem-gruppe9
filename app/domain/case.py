# Kort fortalt: Sagens spilleregler: hvilke skridt en sag må tage og i hvilken rækkefølge, og hvilken
# sagsbehandler der foreslås.
#
# Sagens regler (domænet): hvilke statusskift er lovlige?
# Filen kender intet til database eller API. Den får en status og en hændelse
# og svarer med den nye status, eller afviser med ValueError.
#
# Forløbet har 6 trin: 1 Anmodning, 2 Processpor (rådsmøde og sagsbehandler tildeles),
# 3 Ansøgning, 4 Teknisk validering, 5 Vurdering og 6 Rådsmøde.

# Statusserne i den rækkefølge forløbet normalt går.
STATUSES = [
    "awaiting_plan",          # anmodning modtaget, rådsmøde skal tildeles (trin 2)
    "awaiting_application",   # rådsmøde tildelt, venter på ansøgningen (trin 3)
    "ready_for_validation",   # ansøgning modtaget, klar til teknisk validering (trin 4)
    "awaiting_supplement",    # mangelfuld ansøgning, venter på supplement (tilbage til trin 3)
    "under_assessment",       # teknisk godkendt, sagsbehandleren vurderer materialet (trin 5)
    "ready_for_meeting",      # materialet er tilstrækkeligt, klar til rådsmødet (trin 6)
]

# Den status en ny sag starter i, og den hændelse der gemmes når sagen oprettes.
START_STATUS = "awaiting_plan"
START_EVENT = "request_received"

# Alle lovlige overgange: (nuværende status, hændelse) -> ny status.
# Alt der ikke står her, er ulovligt.
TRANSITIONS = {
    ("awaiting_plan", "meeting_assigned"): "awaiting_application",
    ("awaiting_application", "application_received"): "ready_for_validation",
    ("awaiting_supplement", "application_received"): "ready_for_validation",
    ("ready_for_validation", "supplement_requested"): "awaiting_supplement",
    ("ready_for_validation", "validation_approved"): "under_assessment",
    ("under_assessment", "assessment_approved"): "ready_for_meeting",
    ("under_assessment", "supplement_requested"): "awaiting_supplement",
}


def next_status(status, event_type):
    """Returnér den nye status, eller rejs ValueError hvis overgangen er ulovlig."""
    if (status, event_type) not in TRANSITIONS:
        # API'et laver ValueError om til HTTP 409 (konflikt).
        raise ValueError(f"Ulovlig overgang: {event_type} er ikke tilladt i status {status}")
    return TRANSITIONS[(status, event_type)]


def validation_event(approved):
    """Teknisk validering: godkendt giver validation_approved, afvist giver supplement_requested."""
    return "validation_approved" if approved else "supplement_requested"


def assessment_event(approved):
    """Vurdering: tilstrækkeligt giver assessment_approved, ikke tilstrækkeligt giver supplement_requested."""
    return "assessment_approved" if approved else "supplement_requested"


# Sagsbehandlerne (gruppens navne som testpersoner).
CASEWORKERS = ["Brian", "Mie", "Nicklas", "René", "Tobias"]


def suggest_caseworker(load):
    """Forslag til sagsbehandler: den med lavest belastning (ved lighed den første i listen).
    load er fx resterende estimerede timer {"Brian": 120, "Mie": 31}. Navne der ikke står der, har 0."""
    return min(CASEWORKERS, key=lambda name: load.get(name, 0))
