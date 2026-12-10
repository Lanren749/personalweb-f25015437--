"""可选 LLM 通道：未配置/失败时回退，成功时必须带检索引用。"""

from __future__ import annotations

from app import llm
from app.main import kb
from tests.conftest import login


def _headers(client):
    return login(client, "lin.yizhou")


def test_llm_disabled_falls_back(client, monkeypatch):
    monkeypatch.delenv("FSG_LLM_ENABLED", raising=False)
    response = client.post(
        "/api/kb/ask",
        headers=_headers(client),
        json={"query": "叉车司机需要什么证书", "mode": "llm"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["answered"] is True
    assert body["engine"] == "extractive-fallback"
    assert body["citations"]


def test_llm_success_returns_validated_citations(client, monkeypatch):
    chunk_id = kb.search("叉车司机需要什么证书", top_k=1)[0]["id"]
    monkeypatch.setenv("FSG_LLM_ENABLED", "1")

    def fake_generate(query, evidence):
        assert evidence
        assert chunk_id in {item["id"] for item in evidence}
        return {
            "answer": f"叉车司机必须持有效叉车证。[{chunk_id}]",
            "citations": [
                {
                    "id": chunk_id,
                    "doc_id": "KB-01",
                    "doc_title": "岗位资格与培训规则",
                    "section": "证书要求",
                    "source": "kb-01-岗位资格与培训规则.md",
                    "kind": "内部规则（合成）",
                }
            ],
            "sentences": [],
            "confidence": "medium",
            "engine": "llm",
            "limitations": ["测试替身生成"],
        }

    monkeypatch.setattr(llm, "generate_answer", fake_generate)
    response = client.post(
        "/api/kb/ask",
        headers=_headers(client),
        json={"query": "叉车司机需要什么证书", "mode": "llm"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["engine"] == "llm"
    assert body["answer"].endswith(f"[{chunk_id}]")
    assert [item["id"] for item in body["citations"]] == [chunk_id]


def test_llm_failure_falls_back(client, monkeypatch):
    monkeypatch.setenv("FSG_LLM_ENABLED", "1")
    monkeypatch.setattr(llm, "generate_answer", lambda query, evidence: None)
    body = client.post(
        "/api/kb/ask",
        headers=_headers(client),
        json={"query": "交接单必须包含哪些内容", "mode": "llm"},
    ).json()
    assert body["answered"] is True
    assert body["engine"] == "extractive-fallback"
    assert body["citations"]


def test_llm_not_used_when_retrieval_refuses(client, monkeypatch):
    monkeypatch.setenv("FSG_LLM_ENABLED", "1")
    called = {"count": 0}

    def fake_generate(query, evidence):
        called["count"] += 1
        return None

    monkeypatch.setattr(llm, "generate_answer", fake_generate)
    body = client.post(
        "/api/kb/ask",
        headers=_headers(client),
        json={"query": "今天苏州的天气怎么样", "mode": "llm"},
    ).json()
    assert body["answered"] is False
    assert body["engine"] == "extractive"
    assert called["count"] == 0


def test_llm_status_hides_secret(client, monkeypatch):
    monkeypatch.setenv("FSG_LLM_ENABLED", "1")
    monkeypatch.setenv("FSG_LLM_API_KEY", "sk-test-secret")
    monkeypatch.setenv("FSG_LLM_MODEL", "qwen2.5:0.5b")
    body = client.get("/api/llm/status", headers=_headers(client)).json()
    assert body["enabled"] is True
    assert body["api_key_configured"] is True
    assert "sk-test-secret" not in str(body)
