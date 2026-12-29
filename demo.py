from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)
sync = client.post("/sync-drive?demo=true")
sync.raise_for_status()
print(sync.json())
for question in ["What is our refund policy?", "When is security training due?", "How many vacation days do I get?"]:
    response = client.post("/ask?demo=true", json={"query": question})
    response.raise_for_status()
    print(question, response.json())
