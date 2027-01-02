from types import SimpleNamespace

from backend.services import embedding_service


def test_generate_embedding_mocked(monkeypatch):
    fake_vector = [0.01] * embedding_service.EMBEDDING_DIMENSIONS
    captured = {}

    def fake_embed_content(*, model, contents, config):
        captured["model"] = model
        captured["contents"] = contents
        captured["config"] = config
        return SimpleNamespace(embeddings=[SimpleNamespace(values=fake_vector)])

    monkeypatch.setattr(embedding_service.client.models, "embed_content", fake_embed_content)

    text = "Infosys HR policies include leave and compensation guidelines."
    embedding = embedding_service.generate_embedding(text, task_type="RETRIEVAL_DOCUMENT")

    assert len(embedding) == embedding_service.EMBEDDING_DIMENSIONS
    assert embedding[:3] == [0.01, 0.01, 0.01]
    assert captured["contents"] == text
    assert captured["config"].task_type == "RETRIEVAL_DOCUMENT"
