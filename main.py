from downloader import TLEDownloader
import report
from satellite_filter import SatelliteFilter
from exporter import TLEExporter
from report import ReportGenerator


def main():

    print("=" * 60)
    print("SATELLITE AUTOMATION SYSTEM")
    print("=" * 60)

    # Step 1 - Download latest SatNOGS data
    downloader = TLEDownloader()

    if not downloader.download():
        print("Download Failed.")
        return

    # Step 2 - Filter required satellites
    satellite_filter = SatelliteFilter()

    results = satellite_filter.get_required_satellites()

    satellites = results["filtered"]

    print("\n" + "=" * 60)
    print(f"Required Satellites Found : {len(satellites)}")
    print("=" * 60)

    # Step 3 - Export TLE files
    exporter = TLEExporter()
    exporter.export(satellites)

    report = ReportGenerator()
    report.generate(results)

    print("\n✅ Project Completed Successfully.")


if __name__ == "__main__":
    main()