import os
import re

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.service_account import Credentials

FILES = "https://www.googleapis.com/drive/v3/files"
DOC = "application/vnd.google-apps.document"
PDF = "application/pdf"
TXT = "text/plain"


def connect():
    key = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    folder = os.getenv("DRIVE_FOLDER_ID", "")
    if not key or not re.fullmatch(r"[\w-]+", folder):
        raise ValueError("Set GOOGLE_APPLICATION_CREDENTIALS and DRIVE_FOLDER_ID.")
    auth = Credentials.from_service_account_file(
        key, scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return AuthorizedSession(auth), folder


def files(session, folder):
    params = {
        "q": f"'{folder}' in parents and trashed = false",
        "fields": "nextPageToken,incompleteSearch,files(id,name,mimeType,version)",
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }
    while True:
        response = session.get(FILES, params=params, timeout=30)
        response.raise_for_status()
        page = response.json()
        if page.get("incompleteSearch"):
            raise ValueError("Drive returned incomplete results. Retry sync.")
        for item in page["files"]:
            if item["mimeType"] in (PDF, TXT, DOC):
                yield item
        if not page.get("nextPageToken"):
            break
        params["pageToken"] = page["nextPageToken"]


def download(session, item):
    url = f"{FILES}/{item['id']}"
    if item["mimeType"] == DOC:
        response = session.get(url + "/export", params={"mimeType": TXT}, timeout=60)
    else:
        response = session.get(url, params={"alt": "media", "supportsAllDrives": "true"}, timeout=60)
    response.raise_for_status()
    return response.content
