"""真实调用核验与性能观测：模型调用留痕、耗时响应头、运行指标接口。"""

from __future__ import annotations

from app import llm
from app.main import kb
from tests.conftest import login


def test_process_time_header_present(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert float(response.headers["X-Process-Time-Ms"]) >= 0


def test_metrics_endpoint_reports_latency(client):
    for _ in range(3):
        client.get("/api/health")
    body = client.get("/api/metrics", headers=login(client, "lin.yizhou")).json()
    assert body["requests_total"] >= 3
    assert body["samples"] >= 3
    assert body["p50_ms"] >= 0
    assert body["p95_ms"] >= body["p50_ms"]
    assert "2xx" in body["by_status"]


def test_llm_call_ledger_records_disabled(client, monkeypatch):
    monkeypatch.delenv("FSG_LLM_ENABLED", raising=False)
    body = client.post(
        "/api/kb/ask",
        headers=login(client, "lin.yizhou"),
        json={"query": "叉车司机需要什么证书", "mode": "llm"},
    ).json()
    assert body["engine"] == "extractive-fallback"
    assert body["llm_call"]["status"] == "disabled"
    assert body["llm_call"]["id"].startswith("LC-")

    ledger = client.get("/api/llm/calls", headers=login(client, "fu.jing")).json()
    assert ledger["calls"][0]["status"] == "disabled"
    assert ledger["stats"]["total"] >= 1


def test_llm_call_ledger_records_real_success(client, monkeypatch):
    """用可替换的 HTTP 客户端模拟模型返回，验证耗时、Token 与引用都被留痕。"""
    chunk_id = kb.search("叉车司机需要什么证书", top_k=1)[0]["id"]

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [{"message": {"content": f"叉车司机必须持有效叉车证。[{chunk_id}]"}}],
                "usage": {"prompt_tokens": 128, "completion_tokens": 18},
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setenv("FSG_LLM_ENABLED", "1")
    monkeypatch.setattr(llm.httpx, "Client", FakeClient)

    body = client.post(
        "/api/kb/ask",
        headers=login(client, "lin.yizhou"),
        json={"query": "叉车司机需要什么证书", "mode": "llm"},
    ).json()
    assert body["engine"] == "llm"
    assert body["elapsed_ms"] >= 0
    call = body["llm_call"]
    assert call["status"] == "ok"
    assert call["http_status"] == 200
    assert call["prompt_tokens"] == 128
    assert call["citations"] == [chunk_id]
    assert call["latency_ms"] >= 0

    ledger = client.get("/api/llm/calls", headers=login(client, "fu.jing")).json()
    assert ledger["calls"][0]["status"] == "ok"
    assert ledger["stats"]["ok"] >= 1


def test_llm_ledger_records_rejected_citations(client, monkeypatch):
    """模型回答缺少合法引用时必须作废并回退，且留下失败留痕。"""

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "叉车司机不需要任何证书。"}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setenv("FSG_LLM_ENABLED", "1")
    monkeypatch.setattr(llm.httpx, "Client", FakeClient)

    body = client.post(
        "/api/kb/ask",
        headers=login(client, "lin.yizhou"),
        json={"query": "叉车司机需要什么证书", "mode": "llm"},
    ).json()
    assert body["engine"] == "extractive-fallback"
    assert body["llm_call"]["status"] == "rejected_citations"
    assert body["citations"]


def test_answer_changes_with_question(client):
    """换问法输出必须变化，排除“写死答案”。"""
    headers = login(client, "lin.yizhou")
    first = client.post("/api/kb/ask", headers=headers, json={"query": "叉车司机需要什么证书"}).json()
    second = client.post("/api/kb/ask", headers=headers, json={"query": "交接单必须包含哪些内容"}).json()
    assert first["answered"] and second["answered"]
    assert first["answer"] != second["answer"]
    assert first["citations"][0]["id"] != second["citations"][0]["id"]
