from config import OUTPUT_DIR, GPREDICT_SATDATA_DIR


class GpredictUpdater:
    """
    Writes the freshly exported TLEs into Gpredict's OWN satellite
    database — the satdata/<catalog-number>.sat files — automatically.

    This reproduces Gpredict's manual "Edit -> Update TLE from files"
    step in code. Satellites are matched by NORAD catalog number
    (read from TLE line 1), exactly how Gpredict keys its database, so
    an existing satellite's orbit is refreshed in place and its name /
    settings are preserved.
    """

    def __init__(self, satdata_dir=GPREDICT_SATDATA_DIR, tle_dir=OUTPUT_DIR):
        self.satdata_dir = satdata_dir
        self.tle_dir = tle_dir

    def sync(self):
        """
        Update Gpredict's database from every .tle in tle_dir.

        Returns {'updated', 'created', 'errors'} counts, or None if the
        Gpredict database folder does not exist (nothing was written).
        """
        if not self.satdata_dir.exists():
            return None

        updated = created = errors = 0
        for path in sorted(self.tle_dir.glob("*.tle")):
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
                if len(lines) < 3:
                    continue
                name, tle1, tle2 = lines[0].strip(), lines[1].strip(), lines[2].strip()

                catnum = tle1[2:7].strip()          # NORAD number, cols 3-7 of line 1
                if not catnum.isdigit():
                    errors += 1
                    continue

                sat_file = self.satdata_dir / f"{catnum}.sat"
                if sat_file.exists():
                    self._update(sat_file, tle1, tle2)
                    updated += 1
                else:
                    self._create(sat_file, name, tle1, tle2)
                    created += 1
            except Exception:
                errors += 1

        return {"updated": updated, "created": created, "errors": errors}

    @staticmethod
    def _update(sat_file, tle1, tle2):
        """Replace only the TLE1/TLE2 lines, preserving everything else."""
        out = []
        seen1 = seen2 = False
        for line in sat_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("TLE1="):
                out.append(f"TLE1={tle1}")
                seen1 = True
            elif line.startswith("TLE2="):
                out.append(f"TLE2={tle2}")
                seen2 = True
            else:
                out.append(line)
        if not seen1:
            out.append(f"TLE1={tle1}")
        if not seen2:
            out.append(f"TLE2={tle2}")
        sat_file.write_text("\n".join(out) + "\n", encoding="utf-8")

    @staticmethod
    def _create(sat_file, name, tle1, tle2):
        """Create a new .sat entry for a satellite Gpredict doesn't have yet."""
        sat_file.write_text(
            "[Satellite]\n"
            "VERSION=1.1\n"
            f"NAME={name}\n"
            f"NICKNAME={name}\n"
            f"TLE1={tle1}\n"
            f"TLE2={tle2}\n"
            "STATUS=0\n",
            encoding="utf-8",
        )
