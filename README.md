# DOME Registry Downloader

This repository contains a tool to download the entire public DOME ML Registry database and automatically archive it to Zenodo.

## Description

The script performs the following automated workflow:

1.  **Download:** Queries the DOME registry API (`https://registry.dome-ml.org/api/review`), handles pagination, and saves all records into a single JSON file stamped with the current date (e.g., `DOME_Registry_Download_YYYYMMDD.json`).
2.  **Metadata:** Generates a companion metadata JSON file.
3.  **Archive:** Automatically uploads both files to Zenodo. It creates a new version of the existing deposition, deletes old files, uploads the new ones, updates the version/date metadata, and **publishes** the record immediately.

If the output file for the current day already exists locally, the script will skip the download and proceed directly to the Zenodo upload step.

## Zenodo Integration

The script is configured to update Zenodo Deposition ID: `18301461`.

It handles the full lifecycle:
- Creating a new draft version.
- Cleaning up old files from the draft.
- Uploading the new daily snapshot.
- Publishing the record to mint a new DOI.

**Note:** The script uses a Zenodo Access Token and Deposition ID configured within `download_dome_registry.py`.

## Files

- `download_dome_registry.py`: The main Python script that performs the API calls and aggregation.
- `requirements.txt`: List of Python dependencies (requests).
- `Dockerfile`: Configuration for building a Docker container to run the script.

## Usage

### Local Execution (Python)

1. **Install Dependencies:**
   Ensure you have Python installed, then run:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Script:**
   ```bash
   python download_dome_registry.py
   ```

### Docker Execution

1. **Build the Image:**
   ```bash
   docker build -t dome-downloader .
   ```

2. **Run the Container:**
   To ensure the downloaded JSON file is saved to your host machine (and not lost inside the container), mount the current directory to `/app`:
   ```bash
   docker run --rm -v $(pwd):/app dome-downloader
   ```
   *Note: On Windows PowerShell, use `${PWD}` instead of `$(pwd)`.*

## Output

The script generates two files:
1. `DOME_Registry_Download_YYYYMMDD.json`: Containing the full list of records from the registry.
2. `DOME_Registry_Metadata_YYYYMMDD.json`: Containing metadata about the download (timestamp, record count, file size).
