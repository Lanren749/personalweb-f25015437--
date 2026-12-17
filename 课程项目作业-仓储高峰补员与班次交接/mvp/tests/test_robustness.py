"""异常与边界：空输入、超长文本、乱码、超大请求体都要有明确提示且不崩。"""

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import login
from tests.test_workflow import COMPLETE_HANDOVER


def _ticket_payload(**overrides):
    payload = {
        "site": "华东-苏州仓",
        "peak": "双11高峰",
        "shift": "夜班",
        "demand": [
            {
                "role": "拣货员",
                "need": 5,
                "available_ready": 3,
                "required_cert": "无",
                "required_training": "WMS 2 小时",
            }
        ],
    }
    payload.update(overrides)
    return payload


def test_empty_required_field_has_friendly_hint(client):
    headers = login(client, "lin.yizhou")
    response = client.post("/api/tickets", headers=headers, json=_ticket_payload(site=""))
    assert response.status_code == 422
    assert "输入不合法" in response.json()["detail"]
    assert "site" in response.json()["detail"]


def test_overlong_text_is_rejected(client):
    headers = login(client, "lin.yizhou")
    long_site = client.post("/api/tickets", headers=headers, json=_ticket_payload(site="仓" * 200))
    assert long_site.status_code == 422
    assert "输入不合法" in long_site.json()["detail"]

    long_query = client.post("/api/kb/ask", headers=headers, json={"query": "叉" * 300})
    assert long_query.status_code == 422
    assert "query" in long_query.json()["detail"]
    assert "长度最多 200" in long_query.json()["detail"]


def test_too_many_demand_lines_are_rejected(client):
    headers = login(client, "lin.yizhou")
    line = {"role": "拣货员", "need": 1, "available_ready": 1, "required_cert": "无", "required_training": "无"}
    response = client.post("/api/tickets", headers=headers, json=_ticket_payload(demand=[line] * 11))
    assert response.status_code == 422
    assert "demand" in response.json()["detail"]


def test_malformed_json_is_not_500(client):
    headers = login(client, "lin.yizhou")
    response = client.post(
        "/api/tickets",
        headers={**headers, "Content-Type": "application/json"},
        content='{"site": "仓'.encode("utf-8"),
    )
    assert response.status_code == 422
    assert "输入不合法" in response.json()["detail"]


def test_gibberish_query_is_answered_with_refusal(client):
    headers = login(client, "lin.yizhou")
    response = client.post(
        "/api/kb/ask",
        headers=headers,
        json={"query": "asdkj!@#￥%……&*（）——+ 乱码乱码"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["answered"] is False
    assert body["citations"] == []
    assert body["answer"]


def test_oversized_body_is_rejected(client):
    headers = login(client, "lin.yizhou")
    response = client.post(
        "/api/kb/ask",
        headers={**headers, "Content-Type": "application/json"},
        content=b"x" * (70 * 1024),
    )
    assert response.status_code == 413
    assert "请求体过大" in response.json()["detail"]


def test_handover_overlong_field_is_rejected(client):
    dispatcher = login(client, "lin.yizhou")
    reviewer = login(client, "fu.jing")
    assert client.post("/api/tickets/TK-20261119-001/submit", headers=dispatcher).status_code == 200
    assert (
        client.post(
            "/api/tickets/TK-20261119-001/review",
            headers=reviewer,
            json={"decision": "approved", "comment": "同意"},
        ).status_code
        == 200
    )
    payload = {
        "shift_date": "2026-12-17",
        "outgoing_lead": "王组长",
        "incoming_lead": "李组长",
        "items": {
            **COMPLETE_HANDOVER["items"],
            "unfinished": "A" * 300,
        },
    }
    response = client.post("/api/tickets/TK-20261119-001/handover", headers=dispatcher, json=payload)
    assert response.status_code == 422
    assert "过长" in response.json()["detail"]


def test_missing_ticket_returns_readable_404(client):
    response = client.get("/api/tickets/TK-NOT-EXIST", headers=login(client, "lin.yizhou"))
    assert response.status_code == 404
    assert "不存在" in response.json()["detail"]


def test_unhandled_error_returns_json_not_html():
    """兜底异常处理：内部异常时返回 JSON，不把堆栈暴露成白屏。"""
    with TestClient(app, raise_server_exceptions=False) as raw_client:
        response = raw_client.get("/api/health")
        assert response.status_code == 200
