from datetime import datetime
from config import LOG_DIR


class ReportGenerator:

    def generate(self, results):

        timestamp = datetime.now()

        report_name = f"report_{timestamp.strftime('%Y%m%d_%H%M%S')}.txt"

        report_path = LOG_DIR / report_name

        total_requested = len(results["matched"]) + len(results["missing"])
        total_matched = len(results["matched"])
        total_missing = len(results["missing"])
        total_exported = len(results["filtered"])

        report = []

        report.append("=" * 65)
        report.append("SATELLITE AUTOMATION REPORT")
        report.append("=" * 65)
        report.append("")
        report.append(f"Generated On        : {timestamp.strftime('%d-%m-%Y %H:%M:%S')}")
        report.append("")
        report.append(f"Total Requested     : {total_requested}")
        report.append(f"Matched Satellites  : {total_matched}")
        report.append(f"Missing Satellites  : {total_missing}")
        report.append(f"Exported TLE Files  : {total_exported}")

        report.append("")
        report.append("-" * 65)
        report.append("MISSING SATELLITES")
        report.append("-" * 65)

        if total_missing == 0:
            report.append("None")
        else:
            for satellite in results["missing"]:
                report.append(f"• {satellite}")

        report.append("")
        report.append("-" * 65)
        report.append("ALIAS MAPPINGS USED")
        report.append("-" * 65)

        if len(results["aliases_used"]) == 0:
            report.append("None")
        else:
            for alias in results["aliases_used"]:
                report.append(
                    f"{alias['requested']}  -->  {alias['actual']}"
                )

        report.append("")
        report.append("=" * 65)
        report.append("END OF REPORT")
        report.append("=" * 65)

        # Print to console
        print()

        for line in report:
            print(line)

        # Save report
        with open(report_path, "w", encoding="utf-8") as file:
            file.write("\n".join(report))

        print(f"\n📝 Report saved to:")
        print(report_path)