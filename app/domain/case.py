# Sagens regler (domænet): hvilke statusskift er lovlige?
# Filen kender intet til database eller API. Den får en status og en hændelse
# og svarer med den nye status, eller afviser med ValueError.
#
# Forløbet har 5 trin: 1 Anmodning, 2 Processpor (rådsmøde tildeles),
# 3 Ansøgning, 4 Teknisk validering og 5 Rådsmøde.

# Statusserne i den rækkefølge forløbet normalt går.
STATUSES = [
    "awaiting_plan",          # anmodning modtaget, rådsmøde skal tildeles (trin 2)
    "awaiting_application",   # rådsmøde tildelt, venter på ansøgningen (trin 3)
    "ready_for_validation",   # ansøgning modtaget, klar til teknisk validering (trin 4)
    "awaiting_supplement",    # mangelfuld ansøgning, venter på supplement (tilbage til trin 3)
    "under_assessment",       # godkendt materiale, vurderes frem mod rådsmødet (trin 5)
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
