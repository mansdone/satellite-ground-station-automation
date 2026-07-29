from downloader import TLEDownloader
from satellite_filter import SatelliteFilter
from exporter import TLEExporter
from report import ReportGenerator
from gpredict_sync import GpredictUpdater


class DailyPipeline:
    """
    The once-a-day 'Start Day' preparation, run before tracking begins:

        ① Refresh TLEs from SatNOGS   (download -> filter -> export .tle)
        ② Sync those TLEs into Gpredict's satellite database

    If SatNOGS cannot be reached the run is ABORTED — we never point the
    dish using stale orbital data. run() returns False in that case and
    the caller must NOT start tracking.

    Progress is reported through a log callback so the same pipeline
    drives the UI button and the headless CLI.
    """

    def __init__(self, log_callback=None):
        self.log = log_callback or (lambda level, msg: print(f"[{level}] {msg}"))

    def run(self):
        # ---------------------------------------------------------
        # ① Refresh TLEs
        # ---------------------------------------------------------
        self.log("info", "① Refreshing TLEs from SatNOGS…")
        if not TLEDownloader().download():
            self.log("error",
                     "SatNOGS unreachable — ABORTING. Not tracking on stale "
                     "data. Check the internet connection and try again.")
            return False

        results = SatelliteFilter().get_required_satellites()
        satellites = results["filtered"]
        self.log("info", f"Matched {len(satellites)} satellites "
                         f"({len(results['missing'])} missing).")

        TLEExporter().export(satellites)
        self.log("info", f"Exported {len(satellites)} .tle files to tle_2project/.")

        ReportGenerator().generate(results)

        # ---------------------------------------------------------
        # ② Sync into Gpredict
        # ---------------------------------------------------------
        self.log("info", "② Syncing TLEs into Gpredict database…")
        result = GpredictUpdater().sync()
        if result is None:
            from config import GPREDICT_CANDIDATES
            self.log("warn", "Gpredict database not found — sync skipped "
                             "(tracking is unaffected). Looked for a satdata/ "
                             "folder in:")
            for path in GPREDICT_CANDIDATES:
                self.log("warn", f"    {path}")
            self.log("warn", "Find yours with:  find ~ -type d -name satdata")
            self.log("warn", "then set GPREDICT_DATA_DIR in config.py to its parent.")
        else:
            self.log("info", f"Gpredict: {result['updated']} refreshed, "
                             f"{result['created']} added. Restart Gpredict to load them.")

        self.log("info", "Daily preparation complete. Starting tracker…")
        return True
