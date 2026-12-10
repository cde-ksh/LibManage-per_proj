from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/drive"]

PROJECT_DIR = Path(__file__).resolve().parents[1]
CREDENTIALS_FILE = PROJECT_DIR / "nomies.json"
TOKEN_FILE = PROJECT_DIR / "token.json"


def get_drive_service():
    """Authenticate with Google Drive API and return a Drive service client."""
    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"Google Drive credentials not found at {CREDENTIALS_FILE}"
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE), SCOPES
            )
            creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return build("drive", "v3", credentials=creds)


def get_or_create_folder(service, folder_name: str) -> str:
    """Find a Google Drive folder by name or create it if missing."""
    query = (
        f"name = '{folder_name}' "
        "and mimeType = 'application/vnd.google-apps.folder' "
        "and trashed = false"
    )
    results = (
        service.files()
        .list(q=query, spaces="drive", fields="files(id, name)")
        .execute()
    )
    files = results.get("files", [])
    if files:
        return files[0]["id"]

    metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
    }
    folder = service.files().create(body=metadata, fields="id").execute()
    return folder["id"]


CERTIFICATES_FOLDER_ID = "1a-ZcOUp2hdu1M6Q8POtXO1FjbFbUxIY4"

def upload_to_gdrive(file_path, folder_name: str = "certificates", folder_id: str | None = CERTIFICATES_FOLDER_ID) -> str:
    """Upload a local file into an existing Google Drive folder (or find/create by name)."""
    file_path = Path(file_path)
    service = get_drive_service()
    target_folder_id = folder_id or get_or_create_folder(service, folder_name)

    media = MediaFileUpload(str(file_path), resumable=True)
    metadata = {
        "name": file_path.name,
        "parents": [target_folder_id],
    }
    uploaded = (
        service.files()
        .create(body=metadata, media_body=media, fields="id")
        .execute()
    )
    return uploaded["id"]