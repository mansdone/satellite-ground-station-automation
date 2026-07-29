from config import OUTPUT_DIR


class TLEExporter:

    def export(self, satellites):
        """
        Export each selected satellite into its own .tle file.
        """

        exported = 0

        for satellite in satellites:

            # Original satellite name
            satellite_name = satellite["tle0"].replace("0 ", "").strip()

            # Create a valid filename
            filename = (
                satellite_name
                .replace(" ", "_")
                .replace("-", "_")
                .replace("/", "_")
                .replace("(", "")
                .replace(")", "")
            )

            filepath = OUTPUT_DIR / f"{filename}.tle"

            with open(filepath, "w", encoding="utf-8") as file:

                file.write(satellite_name + "\n")
                file.write(satellite["tle1"] + "\n")
                file.write(satellite["tle2"] + "\n")

            exported += 1

            print(f"📄 Exported -> {filename}.tle")

        print(f"\nTotal Files Exported : {exported}")