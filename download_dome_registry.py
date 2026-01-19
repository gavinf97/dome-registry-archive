import requests
import json
import os
import sys
from datetime import datetime

# --- CONFIGURATION ---
# ⚠️ SECURITY WARNING: Never hardcode tokens in shared scripts. 
# Best practice is to use an environment variable.
TOKEN = "INSERT FROM UNIPD DRIVE FILE"
DEPOSITION_ID = "18301461"  # ID of the LAST published version
HEADERS = {
    "Authorization": f"Bearer {TOKEN}", 
    "Content-Type": "application/json"
}

def upload_to_zenodo(files):
    print(f"--- Starting Zenodo Update Sequence for Deposition {DEPOSITION_ID} ---")
    
    # Ensure headers are correct for JSON API calls
    headers_json = HEADERS.copy()
    if "Content-Type" not in headers_json:
        headers_json["Content-Type"] = "application/json"

    # 1. Create new version (or find existing draft)
    # ---------------------------------------------------------
    print("1. Requesting new version...")
    url_new_version = f"https://zenodo.org/api/deposit/depositions/{DEPOSITION_ID}/actions/newversion"
    r = requests.post(url_new_version, headers=headers_json)
    
    new_version_url = None

    if r.status_code == 201:
        # Created successfully
        new_version_url = r.json()['links']['latest_draft']
        print("   ✅ New version created.")
    elif r.status_code == 400:
        # Likely "Draft already exists"
        print("   ⚠️ Draft already exists (400). Fetching existing draft details from deposition...")
        # Get the deposition details to find the draft link
        r_dep = requests.get(f"https://zenodo.org/api/deposit/depositions/{DEPOSITION_ID}", headers=headers_json)
        r_dep.raise_for_status()
        # The published deposition should have a link to 'latest_draft'
        new_version_url = r_dep.json()['links'].get('latest_draft')
        if not new_version_url:
            print("   ❌ Error: Could not find 'latest_draft' link in deposition details.")
            sys.exit(1)
    else:
        print(f"   ❌ Error creating new version: {r.status_code}")
        print(r.json())
        sys.exit(1)
    
    # 2. Get Draft Details
    # ---------------------------------------------------------
    print(f"2. Fetching draft details from {new_version_url}...")
    r_draft = requests.get(new_version_url, headers=headers_json)
    r_draft.raise_for_status()
    draft_data = r_draft.json()
    draft_id = draft_data['id']
    bucket_url = draft_data['links']['bucket']
    
    print(f"   Draft accessible. Draft ID: {draft_id}")

    # 3. CLEAN SWEEP: Delete Old Files from Draft
    # ---------------------------------------------------------
    print("3. Clearing old files from the draft...")
    files_in_draft = draft_data.get('files', [])
    
    for file in files_in_draft:
        file_id = file['id']
        print(f"   Deleting inherited file: {file['filename']} (ID: {file_id})...")
        r_del = requests.delete(
            f"https://zenodo.org/api/deposit/depositions/{draft_id}/files/{file_id}", 
            headers=headers_json
        )
        if r_del.status_code != 204:
            print(f"   ⚠️ Warning: Could not delete {file['filename']}")

    # 4. Upload New Files
    # ---------------------------------------------------------
    print("4. Uploading new files...")
    for file_path in files:
        filename = os.path.basename(file_path)
        if not os.path.exists(file_path):
             print(f"   ❌ Error: File {file_path} not found.")
             sys.exit(1)

        print(f"   Uploading {filename}...")
        with open(file_path, 'rb') as fp:
            upload_url = f"{bucket_url}/{filename}"
            # Standard requests.put for file upload
            # Zenodo API requires headers for authorization but NOT Content-Type: application/json for files
            r_up = requests.put(
                upload_url, 
                data=fp, 
                headers={"Authorization": f"Bearer {TOKEN}"} 
            )
            r_up.raise_for_status()
            print(f"   ✅ Uploaded: {filename}")

    # 5. Update Metadata (Version & Date)
    # ---------------------------------------------------------
    print("5. Updating metadata (Version & Date)...")
    
    # Get current metadata to modify it
    current_metadata = draft_data['metadata']
    
    # Set new version label
    new_version_label = datetime.now().strftime("%Y.%m.%d")
    current_metadata['version'] = new_version_label
    current_metadata['publication_date'] = datetime.now().strftime("%Y-%m-%d")
    
    # IMPORTANT: Zenodo sometimes errors if you send the 'doi' field back 
    # because it thinks you are trying to change the DOI. Safest to remove it.
    if 'doi' in current_metadata:
        del current_metadata['doi']
    if 'prereserve_doi' in current_metadata:
        del current_metadata['prereserve_doi']

    # Send the update
    url_meta = f"https://zenodo.org/api/deposit/depositions/{draft_id}"
    r_meta = requests.put(
        url_meta, 
        data=json.dumps({'metadata': current_metadata}),
        headers=headers_json
    )
    r_meta.raise_for_status()
    print(f"   ✅ Metadata updated to Version: {new_version_label}")

    # 6. Publish
    # ---------------------------------------------------------
    print("6. Publishing...")
    publish_url = f"https://zenodo.org/api/deposit/depositions/{draft_id}/actions/publish"
    r_pub = requests.post(publish_url, headers=headers_json)
    
    if r_pub.status_code == 202:
        print("\n✅ SUCCESS! New version published.")
        print(f"New DOI: {r_pub.json()['doi']}")
        print(f"URL: {r_pub.json()['links']['record']}")
    else:
        print(f"\n❌ Error publishing: {r_pub.status_code}")
        print(r_pub.json())
        sys.exit(1)

def download_dome_registry():
    # Generate filename with current date (YYYYMMDD)
    date_str = datetime.now().strftime("%Y%m%d")
    filename = f"DOME_Registry_Download_{date_str}.json"
    metadata_filename = f"DOME_Registry_Metadata_{date_str}.json"

    # -- LOGIC FOR DOWNLOADING FILES --
    
    # Check if files already exist
    files_exist = os.path.exists(filename) and os.path.exists(metadata_filename)
    
    if files_exist:
        print(f"Files for {date_str} already exist. Skipping download logic and proceeding to upload.")
    else:
        base_url = "https://registry.dome-ml.org/api/review"
        limit = 1000
        skip = 0
        all_data = []
        print(f"Starting download for {date_str}...")

        while True:
            params = {
                "skip": skip,
                "limit": limit,
                "text": " ",
                "public": "true",
                "sort": "publication.year",
                "asc": "true"
            }
            
            print(f"Fetching records skip={skip}, limit={limit}...")
            try:
                response = requests.get(base_url, params=params)
                response.raise_for_status()
                data = response.json()
            except requests.exceptions.RequestException as e:
                print(f"Error fetching data: {e}")
                sys.exit(1)

            if not data:
                print("Received empty list. Download complete.")
                break
            
            all_data.extend(data)
            skip += limit
            
            if len(data) < limit:
                 print(f"Received {len(data)} records (less than limit). Download complete.")
                 break

        print(f"Total records fetched: {len(all_data)}")
        
        try:
            with open(filename, 'w') as f:
                json.dump(all_data, f, indent=4)
            print(f"Data successfully saved to {filename}")

            file_size = os.path.getsize(filename)
            metadata = {
                "download_timestamp": datetime.now().isoformat(),
                "data_filename": filename,
                "total_records": len(all_data),
                "file_size_bytes": file_size,
                "source_url": base_url
            }

            with open(metadata_filename, 'w') as mf:
                json.dump(metadata, mf, indent=4)
            print(f"Metadata successfully saved to {metadata_filename}")

        except IOError as e:
            print(f"Error saving file: {e}")
            sys.exit(1)

    # Always attempt upload if files exist (either newly downloaded or existing)
    if os.path.exists(filename) and os.path.exists(metadata_filename):
        upload_to_zenodo([filename, metadata_filename])
    else:
        print("❌ Error: Files were not created, cannot upload.")

if __name__ == "__main__":
    download_dome_registry()