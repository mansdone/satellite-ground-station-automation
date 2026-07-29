import json

from config import (
    JSON_FILE,
    SATELLITE_LIST_FILE,
    ALIASES_FILE
)

from utils import normalize_name


class SatelliteFilter:

    def __init__(self):
        self.required_satellites = self.load_required_satellites()
        self.aliases = self.load_aliases()

    def load_required_satellites(self):
        """
        Load all required satellites from satellites.txt
        """

        required = set()

        with open(SATELLITE_LIST_FILE, "r", encoding="utf-8") as file:
            for line in file:
                line = line.strip()

                if line:
                    required.add(normalize_name(line))

        return required

    def load_aliases(self):
        """
        Load aliases from aliases.json
        """

        with open(ALIASES_FILE, "r", encoding="utf-8") as file:
            aliases = json.load(file)

        normalized_aliases = {}

        for requested_name, actual_name in aliases.items():
            normalized_aliases[
                normalize_name(requested_name)
            ] = normalize_name(actual_name)

        return normalized_aliases

    def get_required_satellites(self):
        """
        Filter satellites from the downloaded SatNOGS JSON.
        """

        with open(JSON_FILE, "r", encoding="utf-8") as file:
            all_satellites = json.load(file)

        filtered = []
        matched = set()
        aliases_used = []

        for satellite in all_satellites:

            api_name = normalize_name(satellite["tle0"])

            # ----------------------------------
            # Apply alias mapping
            # ----------------------------------
            for requested_name, actual_name in self.aliases.items():

                if api_name == actual_name:

                    api_name = requested_name

                    aliases_used.append({
                        "requested": requested_name,
                        "actual": actual_name
                    })

                    break

            # ----------------------------------
            # Skip duplicates
            # ----------------------------------
            if api_name in matched:
                continue

            # ----------------------------------
            # Match required satellites
            # ----------------------------------
            if api_name in self.required_satellites:

                filtered.append(satellite)

                matched.add(api_name)

                display_name = satellite["tle0"].replace("0 ", "")

                print(f"✓ Found -> {display_name}")

        missing = sorted(self.required_satellites - matched)

        return {
            "filtered": filtered,
            "matched": matched,
            "missing": missing,
            "aliases_used": aliases_used
        }