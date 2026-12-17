"""可选的真实 LLM 通道：OpenAI 兼容 /chat/completions。

课程默认不启用 LLM，保证离线环境可复现；配置环境变量后，知识库问答会
把检索到的原文片段交给模型生成回答，并由代码校验回答里的引用编号：

- 回答必须带至少一个 ``[KB-xx-yy]`` 引用；
- 引用编号必须来自本次检索到的片段，否则整条回答作废并回退抽取式；
- 调用失败、超时或未配置时同样回退，不影响 Harness 与测试。

支持 Ollama 的 OpenAI 兼容端点，也支持 DeepSeek / OpenAI 等云端服务：

    # 本地 Ollama（推荐课堂演示）
    export FSG_LLM_ENABLED=1
    export FSG_LLM_BASE_URL=http://127.0.0.1:11434/v1
    export FSG_LLM_MODEL=qwen2.5:0.5b

    # 云端示例
    export FSG_LLM_ENABLED=1
    export FSG_LLM_BASE_URL=https://api.deepseek.com/v1
    export FSG_LLM_MODEL=deepseek-chat
    export FSG_LLM_API_KEY=sk-...
"""

from __future__ import annotations

import os
import re
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

CITATION_RE = re.compile(r"\[(KB-\d{2}-\d{2})\]")
_TZ = timezone(timedelta(hours=8))
_MAX_CALLS = 100

# 模型调用留痕：每次尝试（含未启用、失败、引用校验不通过）都记录，
# 便于在页面上把“模型返回结果”和“调用日志”同框截图作为真实调用证据。
_calls: deque = deque(maxlen=_MAX_CALLS)
_call_lock = threading.Lock()
_call_seq = 0

SYSTEM_PROMPT = """你是仓储高峰补员与班次交接业务的知识库助手。
必须遵守以下规则：
1. 只使用用户提供的“可用资料”回答，不得补充资料以外的数字、人名、法规或结论；
2. 每一个事实句末尾必须带引用编号，格式为 [KB-xx-yy]，编号只能取自可用资料；
3. 资料不足时直接回答“知识库中没有足够依据”，并说明缺少什么资料；
4. 区分“内部规则（合成）”“公开资料”和“待核实”内容，公开资料不得当作客户实测数据；
5. 用简洁中文回答，先给结论，再给依据，不要输出 Markdown 表格。"""


def config() -> dict[str, Any]:
    """读取环境变量，返回不含密钥明文的配置。"""
    enabled = os.environ.get("FSG_LLM_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}
    return {
        "enabled": enabled,
        "base_url": os.environ.get("FSG_LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/"),
        "model": os.environ.get("FSG_LLM_MODEL", "qwen2.5:0.5b"),
        "api_key": os.environ.get("FSG_LLM_API_KEY", ""),
        "timeout": float(os.environ.get("FSG_LLM_TIMEOUT", "20")),
    }


def status() -> dict[str, Any]:
    """供前端和演示页查看当前 LLM 配置状态。"""
    cfg = config()
    return {
        "enabled": cfg["enabled"],
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "api_key_configured": bool(cfg["api_key"]),
        "fallback": "extractive",
        "recent": stats(),
    }


# --------------------------------------------------------------------------
# 调用留痕
# --------------------------------------------------------------------------
def _record(
    status_code: str,
    latency_ms: float,
    cfg: dict[str, Any],
    detail: dict[str, Any] | None = None,
    fallback: str = "",
) -> dict[str, Any]:
    global _call_seq
    with _call_lock:
        _call_seq += 1
        record = {
            "id": f"LC-{_call_seq:04d}",
            "at": datetime.now(_TZ).isoformat(timespec="seconds"),
            "status": status_code,
            "model": cfg["model"],
            "base_url": cfg["base_url"],
            "latency_ms": round(latency_ms, 1),
            "fallback": fallback,
        }
        record.update(detail or {})
        _calls.append(record)
        return record


def call_count() -> int:
    with _call_lock:
        return _call_seq


def recent_calls(limit: int = 20) -> list[dict[str, Any]]:
    with _call_lock:
        items = list(_calls)
    return list(reversed(items))[: max(1, limit)]


def stats() -> dict[str, Any]:
    with _call_lock:
        items = list(_calls)
    ok = [item for item in items if item["status"] == "ok"]
    failed = [item for item in items if item["status"] in {"error", "rejected_citations"}]
    latencies = sorted(item["latency_ms"] for item in ok)
    return {
        "total": len(items),
        "ok": len(ok),
        "failed": len(failed),
        "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
        "max_latency_ms": latencies[-1] if latencies else 0.0,
        "last_at": items[-1]["at"] if items else None,
        "last_status": items[-1]["status"] if items else None,
    }


def _build_messages(query: str, evidence: list[dict]) -> list[dict[str, str]]:
    blocks = []
    for item in evidence:
        text = str(item.get("text", "")).strip().replace("\n", " ")
        blocks.append(
            f"[{item['id']}] {item['doc_title']} · {item['section']}\n"
            f"来源：{item['source']}（{item['kind']}）\n{text[:900]}"
        )
    user = f"问题：{query}\n\n可用资料：\n\n" + "\n\n".join(blocks)
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def _validated_citations(answer: str, evidence: list[dict]) -> list[dict] | None:
    referenced = set(CITATION_RE.findall(answer))
    allowed = {item["id"]: item for item in evidence}
    if not referenced or not referenced.issubset(allowed):
        return None
    ordered: list[str] = []
    for cited in CITATION_RE.findall(answer):
        if cited not in ordered:
            ordered.append(cited)
    return [
        {
            "id": cited,
            "doc_id": allowed[cited]["doc_id"],
            "doc_title": allowed[cited]["doc_title"],
            "section": allowed[cited]["section"],
            "source": allowed[cited]["source"],
            "kind": allowed[cited]["kind"],
        }
        for cited in ordered
    ]


def generate_answer(query: str, evidence: list[dict]) -> dict[str, Any] | None:
    """调用真实 LLM；未配置、失败或引用校验不通过时返回 None。"""
    cfg = config()
    started = time.perf_counter()
    if not cfg["enabled"]:
        _record("disabled", 0.0, cfg, {"reason": "未启用 FSG_LLM_ENABLED"}, "extractive")
        return None
    if not evidence:
        _record("no_evidence", 0.0, cfg, {"reason": "本次检索没有可用片段"}, "extractive")
        return None

    headers = {"Content-Type": "application/json"}
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"

    payload = {
        "model": cfg["model"],
        "messages": _build_messages(query, evidence),
        "temperature": 0.1,
        "max_tokens": 600,
        "stream": False,
    }
    http_status = None
    try:
        with httpx.Client(timeout=cfg["timeout"]) as client:
            response = client.post(f"{cfg['base_url']}/chat/completions", headers=headers, json=payload)
            http_status = response.status_code
            response.raise_for_status()
            body = response.json()
            answer = body["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        _record(
            "error",
            (time.perf_counter() - started) * 1000,
            cfg,
            {"http_status": http_status, "reason": f"{type(exc).__name__}: {exc}"[:200]},
            "extractive",
        )
        return None

    elapsed = (time.perf_counter() - started) * 1000
    usage = body.get("usage") or {}
    citations = _validated_citations(answer, evidence)
    if citations is None:
        _record(
            "rejected_citations",
            elapsed,
            cfg,
            {
                "http_status": http_status,
                "answer_chars": len(answer),
                "reason": "回答缺少 [KB-xx-yy] 引用或引用超出本次检索片段",
            },
            "extractive",
        )
        return None

    record = _record(
        "ok",
        elapsed,
        cfg,
        {
            "http_status": http_status,
            "answer_chars": len(answer),
            "citations": [item["id"] for item in citations],
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
        },
    )

    return {
        "answer": answer,
        "citations": citations,
        "sentences": [],
        "confidence": "medium",
        "engine": "llm",
        "call_id": record["id"],
        "latency_ms": record["latency_ms"],
        "limitations": [
            f"由 {cfg['model']} 生成，引用编号已按检索片段校验",
            "生成内容仍需业务人员复核，不能直接作为派岗或录用决定",
        ],
    }
