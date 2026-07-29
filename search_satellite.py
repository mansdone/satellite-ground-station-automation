import json
from config import JSON_FILE

with open(JSON_FILE, "r", encoding="utf-8") as f:
    satellites = json.load(f)

search = input("Satellite: ").upper()

for sat in satellites:
    if search in sat["tle0"].upper():
        print(sat["tle0"])