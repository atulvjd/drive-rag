import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from api.main import app, stores
from connectors import drive
from embedding import ollama
from processing.text import chunks
from search.store import Store


class Tests(unittest.TestCase):
    def test_chunking(self):
        text = "First sentence. " * 150
        parts = list(chunks(text))
        self.assertTrue(len(parts) > 1)
        self.assertTrue(all(len(part) <= 950 for part in parts))
        self.assertTrue(parts[0].endswith("."))
        self.assertEqual(list(chunks("  a\n\tb ")), ["a b"])

    def test_drive(self):
        session = MagicMock()
        first, second, doc, txt = [MagicMock() for _ in range(4)]
        first.json.return_value = {"files": [dict(id="a", name="Guide", version="1", mimeType=drive.DOC)],
                                   "nextPageToken": "next"}
        second.json.return_value = {"files": [dict(id="b", name="b.txt", version="1", mimeType=drive.TXT)]}
        doc.content, txt.content = b"refunds", b"security"
        session.get.side_effect = [first, doc, second, txt, first, second, second]
        client = TestClient(app)
        with tempfile.TemporaryDirectory() as folder, patch.object(drive, "connect", return_value=(session, "folder")), \
                patch.object(ollama, "embed", side_effect=lambda texts: [
                    [1, 0] if "refund" in text else [0, 1] for text in texts]):
            path = Path(folder) / "test.json"
            store = Store(path)
            with patch.dict(stores, gdrive=store):
                self.assertEqual(client.post("/ask", json={"query": "refund"}).status_code, 409)
                self.assertEqual(client.post("/sync-drive").json()["updated"], 2)
                self.assertTrue(session.get.call_args_list[1].args[0].endswith("/a/export"))
                self.assertEqual(session.get.call_args_list[2].kwargs["params"]["pageToken"], "next")
                self.assertEqual(session.get.call_args_list[3].kwargs["params"]["alt"], "media")
                self.assertEqual(client.post("/sync-drive").json()["updated"], 0)
                self.assertEqual(Store(path).search("refund")[0]["file_name"], "Guide")
                self.assertEqual(len(store.search("refund", "b.txt")), 1)
                with patch.object(ollama, "call", return_value={"response": '{"answer":"yes","ids":[1,99]}'}):
                    self.assertEqual(client.post("/ask", json={"query": "refund"}).json()["sources"], ["Guide"])
                self.assertEqual(client.post("/sync-drive").json()["documents"], 1)
                self.assertFalse(store.search("refund", "Guide"))
                self.assertEqual(client.post("/ask", json={"query": " "}).status_code, 422)

    def test_failed_sync_keeps_previous_data(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ollama, "embed", return_value=[[1, 0]]):
            store = Store(Path(folder) / "test.json")
            item = dict(id="1", name="a.txt", version="1", mimeType=drive.TXT)
            store.sync([item], lambda _: b"hello", "gdrive")
            item["version"] = "2"
            with self.assertRaises(OSError):
                store.sync([item], MagicMock(side_effect=OSError), "gdrive")
            self.assertEqual(Store(store.path).docs["1"]["version"], "1")
