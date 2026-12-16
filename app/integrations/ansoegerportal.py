# Kort fortalt: Efterligner den eksterne ansøgerportal, der sender en ny anmodning ind, så forløbet
# kan afprøves uden den rigtige portal.

import os

import httpx

# API'ets adresse hentes fra en miljøvariabel.
# Hvis variablen ikke er defineret, anvendes localhost.
# Dette understøtter Externalized Configuration.
API_URL = os.getenv("API_URL", "http://localhost:8000")


# Simulerer, at ansøgerportalen sender en anmodning om
# lægemiddelvurdering til sagskoordineringsløsningen.
# Ansøgeren skriver i anmodningen, hvilken dag 0 (ansøgningsdag) de ønsker.
def create_case(reference, applicant, medicine, request_date=None, requested_day=None):

    # Payload indeholder de oplysninger, der skal sendes
    # til API'et i henhold til vores fælles API-kontrakt.
    payload = {
        "reference": reference,
        "applicant": applicant,
        "medicine": medicine,
        "request_date": request_date,
        "requested_day": requested_day
    }

    # Sender en HTTP POST-forespørgsel med JSON-data.
    # Timeout forhindrer klienten i at vente ubegrænset.
    response = httpx.post(
        f"{API_URL}/sager",
        json=payload,
        timeout=10.0
    )

    # 409: anmodningen findes allerede (fx hvis scriptet køres igen uden at nulstille databasen).
    # Det er ikke en fejl i demoen, så scriptet fortsætter med næste anmodning.
    if response.status_code == 409:
        print(f"Anmodning {reference} findes allerede:", response.json()["detail"])
        return None

    # Rejser en exception ved andre fejlstatusser.
    response.raise_for_status()

    # Konverterer API'ets JSON-svar til en Python-dictionary.
    return response.json()

# Styrer rækkefølgen af handlingerne i simuleringen af ansøgerportalen.
def main():

    # Simulerer, at ansøgerportalen sender en ny anmodning (trin 1) med fiktive testdata.
    # Ønsket dag 0 er 15. januar 2027. Medicinrådet retter den til rådsmødet 19. maj 2027
    # (ansøgningsdag 13. januar 2027), når rådsmødet tildeles i webappen (trin 2).
    case = create_case(
        reference="EMS001",
        applicant="Demo Pharma",
        medicine="Test B",
        request_date="2026-10-15",
        requested_day="2027-01-15"
    )
    if case:
        print("Anmodning oprettet:", case["reference"], "ønsket dag 0:", case["requested_day"])

    # En ældre anmodning med ønsket dag 0 i november 2026. Den får rådsmødet 17. marts 2027,
    # hvis ansøgningsdag 11. november 2026 allerede er passeret, så fristen vises som overskredet.
    old_case = create_case(
        reference="EMS002",
        applicant="Demo Pharma",
        medicine="Test C",
        request_date="2026-08-01",
        requested_day="2026-11-10"
    )
    if old_case:
        print("Anmodning oprettet:", old_case["reference"], "ønsket dag 0:", old_case["requested_day"])


# Starter kun simuleringen, hvis filen afvikles direkte.
# Ved import fra andre Python-filer køres main() ikke.
if __name__ == "__main__":
    main()
