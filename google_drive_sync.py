import os
import io
import hashlib
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle

# --- CONFIG ---
SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
LOCAL_FOLDER = "/home/pi/slideshow/photos"
DRIVE_FOLDER_ID = "1bJ6CwS47ubx-wkJzhdfcBbJmHDcVu-lc"

# --- AUTH ---
creds = None
TOKEN_PATH = 'token.pickle'
CREDENTIALS_PATH = 'credentials.json'

if os.path.exists(TOKEN_PATH):
    with open(TOKEN_PATH, 'rb') as token:
        creds = pickle.load(token)

if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
        # Try console auth if available, else fallback to local server
        try:
            creds = flow.run_console()
        except AttributeError:
            print("Console auth not available; starting local server...")
            creds = flow.run_local_server(port=8080, open_browser=False)

    with open(TOKEN_PATH, 'wb') as token:
        pickle.dump(creds, token)

service = build('drive', 'v3', credentials=creds)

# --- HELPER: MD5 hash for local file ---
def md5_file(path):
    hash_md5 = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

# --- 1. Get file list from Drive ---
drive_files = {}
page_token = None
while True:
    results = service.files().list(
        q=f"'{DRIVE_FOLDER_ID}' in parents and trashed = false",
        fields="nextPageToken, files(id, name, md5Checksum)",
        pageToken=page_token
    ).execute()
    for f in results.get("files", []):
        drive_files[f["name"]] = f
    page_token = results.get("nextPageToken", None)
    if page_token is None:
        break

# --- 2. Get file list from local folder ---
os.makedirs(LOCAL_FOLDER, exist_ok=True)
local_files = {f: md5_file(os.path.join(LOCAL_FOLDER, f)) for f in os.listdir(LOCAL_FOLDER)}

# --- 3. Sync from Drive ---
# Download missing or updated files
for name, file_meta in drive_files.items():
    local_path = os.path.join(LOCAL_FOLDER, name)
    if name not in local_files or local_files[name] != file_meta.get("md5Checksum"):
        print(f"Downloading {name}...")
        request = service.files().get_media(fileId=file_meta["id"])
        fh = io.FileIO(local_path, "wb")
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status:
                print(f"  {int(status.progress()*100)}%")
        fh.close()

# Delete local files not on Drive
for name in local_files.keys():
    if name not in drive_files:
        print(f"Deleting local {name}...")
        os.remove(os.path.join(LOCAL_FOLDER, name))

print("✅ Sync complete.")
