# Satellite Ground Station Automation

Software that runs the PES University satellite ground station without a human
at the controls. Each day it pulls fresh orbital data, predicts every pass over
Bengaluru, and steers the antenna to follow each satellite across the sky. It
holds the dish inside mechanical safety limits and parks it between passes.

## What it does

1. **Fetches orbital data.** Downloads the latest TLE (two-line element) sets
   from the SatNOGS database and filters them to the station's watch list,
   resolving name aliases and duplicates.
2. **Syncs Gpredict.** Writes the fresh TLEs straight into Gpredict's satellite
   database, replacing a manual menu step.
3. **Predicts passes.** Uses Skyfield (SGP4) to compute rise, culmination and
   set times, and live azimuth, elevation and range, for every satellite over
   the station.
4. **Tracks autonomously.** Picks the next satellite to rise, streams
   azimuth/elevation to the rotator once a second over Hamlib's `rotctld` TCP
   protocol, parks at loss of signal, and moves on to the next pass.
5. **Enforces safety.** Never commands the dish below a 25° elevation floor
   (the mount's weight and balance limit) or outside the allowed azimuth sector,
   including sectors that wrap past 0°.

## Architecture

```
SatNOGS API ──► downloader ──► satellite_filter ──► exporter ──► tle_2project/*.tle
                                    (aliases,             │
                                  normalisation)          ├──► gpredict_sync ──► Gpredict satdata/
                                                          │
                                                          ▼
                                          tracker (Skyfield / SGP4 pass prediction)
                                                          │
                                                          ▼
                     ui (Tkinter) ◄── engine (tracking loop) ──► safety ──► rotator ──► rotctld ──► antenna
                                                                                        ▲
                                                                       fake_rotctld (simulator for testing)
```

`engine.py` is UI-agnostic: it reports through log and status callbacks, so the
same loop drives the Tkinter dashboard, the headless CLI, or a future web UI.

## Usage

```bash
pip install -r requirements.txt
```

**Daily data refresh only:**

```bash
python main.py
```

**Tracking CLI:**

```bash
python track.py list                       # satellites available
python track.py pos "ISS ZARYA"            # current az / el / range
python track.py predict "ISS ZARYA" --hours 24
python track.py track "ISS ZARYA"          # live-track one satellite
python track.py auto                       # track every pass, forever
python track.py day                        # refresh TLEs + Gpredict, then auto-track
```

**Dashboard:**

```bash
python ui.py
```

### Testing without hardware

`fake_rotctld.py` implements the subset of the `rotctld` protocol the tracker
uses (`P`, `p`, `S`, `q`) and simulates a rotator slewing at a fixed rate. Run
it, then any tracking command, and you can watch the virtual dish follow a real
pass:

```bash
python fake_rotctld.py
python track.py auto
```

This simulator was written before the controller, so the controller was tested
end to end before the hardware was available.

## Configuration

Everything lives in `config.py`:

| Setting | Default |
|---|---|
| Station location | PES University, 12.9351° N, 77.5350° E, 900 m |
| Rotator daemon | `127.0.0.1:4533` |
| Elevation limits | 25° to 90° |
| Park position | az 0°, el 25° |
| Update interval | 1 s |
| Pass search window | 24 h |

The watch list is `satellites.txt`; alternate catalogue names go in
`aliases.json`.

## Author

Mohammed Jawwaad Sheriff, B.Tech Computer Science, PES University
