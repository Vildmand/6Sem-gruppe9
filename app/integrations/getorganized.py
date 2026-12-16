# Kort fortalt: Efterligner journalsystemet GetOrganized, hvor sagens hændelser arkiveres. Kan også
# efterligne, at systemet er nede.
#
# Simulerer journalisering af en hændelse i GetOrganized.
# Funktionen modtager en hændelse fra workeren.
# simulate_failure gør det muligt at fremprovokere en fejl.
def journalize(event: dict, simulate_failure: bool = False) -> str:

    # Simulerer, at journalsystemet midlertidigt
    # er utilgængeligt (Fault Injection).
    if simulate_failure:
        raise ConnectionError("GetOrganized er utilgængeligt")

    # Udtrækker hændelsens unikke identifikator.
    event_id = event["event_id"]

    # Genererer en deterministisk journalreference.
    # Samme event_id giver altid samme reference,
    # hvilket understøtter Idempotency.
    journal_reference = f"GO-{event_id}"

    # Returnerer referencen til workeren, som efterfølgende
    # registrerer resultatet i Outbox-tabellen.
    return journal_reference
