from utils import normalize_name

tests = [
    "0 ISS (ZARYA)",
    "OCEANSAT-3",
    "BLUEWALKER-3",
    "CARTOSAT-2A",
    "GSAT-6",
    "Resourcesat 2",
    "MATS"
]

for t in tests:
    print(f"{t:25} --> {normalize_name(t)}")    