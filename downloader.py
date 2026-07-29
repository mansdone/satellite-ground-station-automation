import requests
import json
from config import SATNOGS_URL, JSON_FILE


class TLEDownloader:

    def __init__(self):
        self.url = SATNOGS_URL

    def download(self):

        print("=" * 50)
        print("Connecting to SatNOGS...")
        print("=" * 50)

        try:

            response = requests.get(self.url, timeout=30)

            response.raise_for_status()

            satellites = response.json()

            with open(JSON_FILE, "w", encoding="utf-8") as file:
                json.dump(satellites, file, indent=4)

            print(f"Download Successful!")
            print(f"Saved to : {JSON_FILE}")
            print(f"Total Satellites : {len(satellites)}")

            return True

        except requests.exceptions.RequestException as e:

            print("Download Failed")
            print(e)

            return False