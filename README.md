# Satellite Ground Station Automation System (SGSAS)

## Project Overview

The Satellite Automation System automates the process 
of downloading the latest satellite TLE (Two-Line Element) data from the SatNOGS Database, filtering only the required satellites, and generating individual `.tle` files that can later be used by satellite tracking software such as Gpredict.

This project eliminates the need for manually searching, downloading, and creating TLE files for each satellite.

---

# Features

- Downloads the latest TLE database directly from SatNOGS
- Stores the downloaded database locally
- Reads the required satellite list from `satellites.txt`
- Normalizes satellite names for accurate matching
- Supports configurable satellite aliases using `aliases.json`
- Prevents duplicate satellite exports
- Generates one `.tle` file per satellite
- Produces a detailed execution report
- Saves reports inside the `logs/` directory

---

# Project Structure

```
SatelliteAutomation/
│
├── cache/
│   └── satellites.json
│
├── logs/
│   └── report_YYYYMMDD_HHMMSS.txt
│
├── tle_2project/
│   └── *.tle
│
├── aliases.json
├── satellites.txt
│
├── config.py
├── downloader.py
├── exporter.py
├── satellite_filter.py
├── report.py
├── utils.py
├── main.py
│
├── requirements.txt
└── README.md
```

---

# Workflow

```
SatNOGS Database
        │
        ▼
Download Latest JSON
        │
        ▼
Store Locally
        │
        ▼
Read Required Satellites
        │
        ▼
Normalize Names
        │
        ▼
Apply Alias Mapping
        │
        ▼
Remove Duplicate Matches
        │
        ▼
Generate .tle Files
        │
        ▼
Generate Report
```

---

# Required Files

## satellites.txt

Contains the list of satellites to be exported.

Example:

```
ISS
ARCSAT
BLUEWALKER 3
CARTOSAT 2A
```

---

## aliases.json

Contains alternate names used by the SatNOGS database.

Example:

```json
{
    "ARCSAT": "ARCSAT 1"
}
```

---

# Output

## Generated TLE Files

Each satellite is exported as an individual `.tle` file.

Example:

```
ISS_ZARYA.tle

CARTOSAT_2A.tle

BLUEWALKER_3.tle
```

Each file contains:

```
Satellite Name
TLE Line 1
TLE Line 2
```

---

## Report

A report is generated after every execution.

Example:

```
Total Requested : 21

Matched : 19

Missing : 2

Exported : 19
```

The report is saved inside:

```
logs/
```

---

# Requirements

Python 3.10 or later

Required packages:

```
requests
```

Install dependencies using:

```bash
pip install -r requirements.txt
```

---

# Running the Project

Execute:

```bash
python main.py
```

---

# Current Results

Current implementation successfully:

- Downloads the latest SatNOGS database
- Filters required satellites
- Exports individual TLE files
- Generates execution reports

Current missing satellites:

- GSAT-6
- OCEANSAT 3

These satellites are currently unavailable in the latest SatNOGS database and therefore are reported as missing rather than exported.

---

# Future Enhancements

- Automatic integration with Gpredict
- Automatic TLE refresh
- Scheduled downloads
- Graphical User Interface (GUI)
- Automatic orbit prediction
- Pass scheduling
- Multi-source TLE support

---

# Author

**Mohammed Jawwaad Sheriff**

Bachelor of Technology (Computer Science Engineering)

PES University

---

# Version

Version 1.0

Status: **Phase 1 Complete**