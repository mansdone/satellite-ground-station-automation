import json
from config import JSON_FILE

with open(JSON_FILE, "r", encoding="utf-8") as file:
    satellites = json.load(file)

print(f"Total Satellites : {len(satellites)}")

print("\nFirst Satellite:\n")

for key, value in satellites[0].items():
    print(f"{key} : {value}")