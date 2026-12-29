import re
from io import BytesIO

from pypdf import PdfReader


def extract(data, mime):
    if mime == "application/pdf":
        return "\n\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
    return data.decode("utf-8-sig")


def chunks(text, size=950, overlap=130):
    text = re.sub(r"\s+", " ", text.replace("\x00", "")).strip()
    while len(text) > size:
        # Prefer a sentence boundary in the second half of the window.
        end = text.rfind(". ", size // 2, size)
        if end < 0:
            end = text.rfind(" ", size // 2, size)
        end = end + 1 if end >= 0 else size
        yield text[:end].strip()
        start = text.find(" ", end - overlap, end)
        text = text[start + 1 if start >= 0 else end - overlap:].strip()
    if text:
        yield text
