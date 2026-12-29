# Ask Drive

Ask questions about PDFs, Google Docs and UTF-8 text files. Answers include the filenames used. The app runs locally with FastAPI, FAISS and Ollama.

## Try it on a Mac

Start Ollama, then double-click **Demo.command** or run `bash Demo.command` from this folder. It uses Apple's command-line Python, installs dependencies in a virtual environment and downloads any missing models. It runs three questions through the API using the two sample files. No Google account is needed for the demo.

## Manual setup

Use Python 3.11 or 3.12 and a running Ollama instance. From the project folder run these commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull mxbai-embed-large
ollama pull llama3.2:3b
python demo.py
```

## Connect Google Drive

1. Enable the Google Drive API in a Google Cloud project. Create a service account and download its JSON key. Keep the key outside this repository.
2. Share one Drive folder with the service account email as a **Viewer**. Add documents directly inside it. Copy the folder ID from the URL after `/folders/`.
3. Replace both values below and start the server.

```sh
source .venv/bin/activate
export GOOGLE_APPLICATION_CREDENTIALS="/absolute/path/to/key.json"
export DRIVE_FOLDER_ID="your-folder-id"
python -m uvicorn api.main:app
```

Open [interactive API docs](http://127.0.0.1:8000/docs) or use a second terminal.

```sh
curl -X POST http://127.0.0.1:8000/sync-drive
curl http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  -d '{"query":"What is our refund policy?"}'
```

Run sync again after files change. To limit search, add `"file_name":"refunds.txt"` to the question body. For sample data, append `?demo=true` to **both** endpoints. The collections are separate.

## Sample results

These answers came from the included demo. Model wording can vary.

**What is our refund policy?**

```json
{"answer":"Customers can request a refund within 30 days of purchase. Approved refunds go back to the original payment method within five business days.","sources":["refunds.txt"]}
```

**When is security training due?**

```json
{"answer":"within 14 days of joining","sources":["onboarding.txt"]}
```

**How many vacation days do I get?**

```json
{"answer":"I couldn't find that in the documents.","sources":[]}
```

## How it works

- **connectors/** lists Drive files page by page with read-only access. It exports Docs as text and downloads PDF and TXT files.
- **processing/** extracts PDF text with pypdf, normalizes whitespace and splits near sentence boundaries at up to 950 characters with roughly 130 characters of overlap.
- **embedding/** sends up to 16 chunks per batch to mxbai-embed-large through local Ollama.
- **search/** saves chunks, vectors, document IDs, names, versions and source in a local JSON snapshot. Sync reuses unchanged versions and drops removed files. A failed download leaves the previous snapshot intact.
- **api/** embeds each question and uses FAISS cosine similarity to select up to four excerpts. Llama returns an answer and excerpt numbers. The app maps valid numbers to filenames.

## Scope and tests

Run `python -m unittest -v` in the active environment. Tests simulate Drive and model responses. The demo uses real local models.

Designed for a small, trusted folder and one server process. FAISS rebuilds its in-memory index per question. Nested folders and OCR are out of scope. The sync response lists files with no extracted text under `empty`. Google export limits apply. Citations identify model-selected excerpts and cannot guarantee accuracy.

Keep the API on localhost. It has no user authentication. Local snapshots contain readable document text. Refresh after permission changes and remove the local data folder when finished.
