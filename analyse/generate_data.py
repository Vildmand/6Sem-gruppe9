# Laver syntetiske (opdigtede) sager til at træne risikomodellen. Ingen rigtige data.
# Kør fra projektets rod: python analyse/generate_data.py  ->  analyse/cases.csv
#
# Hver sag beskrives med tre tal (de samme som risk.py bruger):
#   days_left    dage til sagens frist (negativ = fristen er overskredet)
#   supplements  hvor mange gange ansøgningen er sendt retur til supplering
#   step         hvor langt sagen er i forløbet (0 = venter på ansøgning ... 4 = møde tildelt)
# og et svar:
#   missed_meeting  1 hvis sagen missede sit rådsmøde, ellers 0
import csv
import random
from pathlib import Path

random.seed(42)                      # samme "tilfældige" data hver gang
OUTPUT = Path(__file__).parent / "cases.csv"

rows = []
for _ in range(1000):
    days_left = random.randint(-30, 120)
    supplements = random.choice([0, 0, 0, 1, 1, 2, 3])
    step = random.randint(0, 4)
    # Vores antagelse: kort tid, mange suppleringer og et tidligt trin giver større risiko.
    risk = 0.6 * (days_left < 30) + 0.25 * supplements + 0.15 * (step < 2) - 0.4 * (step == 4)
    missed = 1 if risk + random.uniform(-0.3, 0.3) > 0.5 else 0   # lidt støj, så det ligner virkeligheden
    rows.append([days_left, supplements, step, missed])

with open(OUTPUT, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["days_left", "supplements", "step", "missed_meeting"])
    writer.writerows(rows)

print(f"Gemte {len(rows)} syntetiske sager i {OUTPUT}")
