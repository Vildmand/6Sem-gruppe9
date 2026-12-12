# Sagens regler (domænet): hvilke statusskift er lovlige?
# Filen kender intet til database eller API. Den får en status og en hændelse
# og svarer med den nye status, eller afviser med ValueError.

# De fem statusser en sag kan have, i den rækkefølge forløbet normalt går.
STATUSES = [
    "awaiting_application",   # venter på ansøgningen
    "ready_for_validation",   # ansøgning modtaget, klar til teknisk validering
    "awaiting_supplement",    # mangelfuld ansøgning, venter på supplement
    "under_assessment",       # godkendt materiale, klar til at få et rådsmøde
    "meeting_scheduled",      # sagen er tilknyttet et rådsmøde
]

# Den status en ny sag starter i, og den hændelse der gemmes når sagen oprettes.
START_STATUS = "awaiting_application"
START_EVENT = "request_received"

# Alle lovlige overgange: (nuværende status, hændelse) -> ny status.
# Alt der ikke står her, er ulovligt.
TRANSITIONS = {
    ("awaiting_application", "application_received"): "ready_for_validation",
    ("awaiting_supplement", "application_received"): "ready_for_validation",
    ("ready_for_validation", "supplement_requested"): "awaiting_supplement",
    ("ready_for_validation", "validation_approved"): "under_assessment",
    ("under_assessment", "meeting_assigned"): "meeting_scheduled",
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
