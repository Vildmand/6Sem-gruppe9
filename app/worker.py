# Kort fortalt: Et baggrundsprogram, der løbende sender nye hændelser fra køen til journalsystemet og
# prøver igen, hvis det fejler.

import logging
import os
import time

from app.database import repository
from app.integrations import getorganized

# Angiver intervallet mellem hver gennemgang af Outbox.
# Kan konfigureres gennem en miljøvariabel.
# Standardintervallet er 5 sekunder.
POLL_INTERVAL = float(os.getenv("POLL_INTERVAL", "5"))

# Fault Injection til demo: GETORGANIZED_FAIL=1 i compose.yaml får hvert
# leveringsforsøg til at fejle, så retry og status "failed" kan vises live.
SIMULATE_FAILURE = os.getenv("GETORGANIZED_FAIL", "0") == "1"

# Opretter en logger specifikt til worker-modulet.
logger = logging.getLogger(__name__)

# Behandler ventende hændelser og understøtter
# kontrolleret simulering af leveringsfejl.
def process_outbox(simulate_failure: bool = False):

    # Henter alle ventende hændelser gennem repository.
    events = repository.fetch_pending_outbox()

    # Gennemgår hændelserne én ad gangen.
    for event in events:

        event_id = event["event_id"]

        # Logger starten på et leveringsforsøg.
        logger.info("Behandler event_id=%s", event_id)

        try:
            # Forsøger at journalisere hændelsen.
            # Videresender indstillingen for Fault Injection.
            journal_reference = getorganized.journalize(
                event,
                simulate_failure=simulate_failure
            )

        except ConnectionError as error:

            # Registrerer det mislykkede leveringsforsøg.
            result = repository.record_delivery(event_id)

            # Logger fejlen og den aktuelle leveringsstatus.
            logger.warning(
                "event_id=%s attempts=%s status=%s error=%s",
                event_id,
                result["attempts"],
                result["delivery_status"],
                error
            )

            # Logger en alvorligere fejl, hvis alle forsøg er brugt.
            if result["delivery_status"] == "failed":
                logger.error(
                    "event_id=%s har opbrugt alle leveringsforsøg",
                    event_id
                )

        else:

            # Registrerer den succesfulde levering.
            result = repository.record_delivery(
                event_id,
                journal_reference=journal_reference
            )

            # Logger resultatet af journaliseringen.
            logger.info(
                "event_id=%s attempts=%s status=%s journal_reference=%s",
                event_id,
                result["attempts"],
                result["delivery_status"],
                journal_reference
            )

# Starter workeren som en kontinuerlig baggrundsproces.
def main():

    # Konfigurerer logniveau og format for logmeddelelser.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s"
    )

    # Initialiserer databasen ved opstart.
    repository.init_db()

    logger.info("Worker startet")

    # Behandler kontinuerligt ventende hændelser.
    while True:

        process_outbox(simulate_failure=SIMULATE_FAILURE)

        # Venter inden næste gennemgang af Outbox.
        time.sleep(POLL_INTERVAL)


# Starter kun workeren, hvis modulet afvikles direkte.
# Dette gør det muligt at importere process_outbox()
# i automatiserede tests uden at starte det uendelige loop.
if __name__ == "__main__":
    main()
