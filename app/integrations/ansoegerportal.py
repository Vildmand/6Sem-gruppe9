import os

import httpx

# API'ets adresse hentes fra en miljøvariabel.
# Hvis variablen ikke er defineret, anvendes localhost.
# Dette understøtter Externalized Configuration.
API_URL = os.getenv("API_URL", "http://localhost:8000")


# Simulerer, at ansøgerportalen sender en anmodning om
# lægemiddelvurdering til sagskoordineringsløsningen.
def create_case(reference, applicant, medicine, request_date=None):

    # Payload indeholder de oplysninger, der skal sendes
    # til API'et i henhold til vores fælles API-kontrakt.
    payload = {
        "reference": reference,
        "applicant": applicant,
        "medicine": medicine,
        "request_date": request_date
    }

    # Sender en HTTP POST-forespørgsel med JSON-data.
    # Timeout forhindrer klienten i at vente ubegrænset.
    response = httpx.post(
        f"{API_URL}/sager",
        json=payload,
        timeout=10.0
    )

    # Rejser en exception, hvis API'et returnerer en fejlstatus.
    response.raise_for_status()

    # Konverterer API'ets JSON-svar til en Python-dictionary.
    return response.json()

# Styrer rækkefølgen af handlingerne i simuleringen af ansøgerportalen.
def main():

    # Simulerer, at ansøgerportalen sender en ny anmodning (trin 1)
    # om lægemiddelvurdering med fiktive testdata.
    case = create_case(
        reference="EMS001",
        applicant="Demo Pharma",
        medicine="Test B",
        request_date="2026-10-15"
    )

    print("Anmodning oprettet:")
    print(case)

    # Sekretariatet vælger herefter rådsmøde (trin 2) i webappen.
    print("Tidligste rådsmøde:", case["earliest_meeting_date"])

    # En ældre anmodning. Vælges rådsmødet 17. marts 2027 i webappen, er ansøgningsdagen
    # 11. november 2026 allerede passeret, og fristen vises som overskredet.
    old_case = create_case(
        reference="EMS002",
        applicant="Demo Pharma",
        medicine="Test C",
        request_date="2026-08-01"
    )
    print("Ældre anmodning oprettet, tidligste rådsmøde:", old_case["earliest_meeting_date"])


# Starter kun simuleringen, hvis filen afvikles direkte.
# Ved import fra andre Python-filer køres main() ikke.
if __name__ == "__main__":
    main()
