"""FastAPI 应用：补员工单 + 知识库 RAG + 知识图谱 / Wiki + 分层权限 + 审计。"""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter, deque
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import auth, llm
from app.domain import (
    STATUS_LABELS,
    analyze_ticket,
    audit_ticket_view,
    evaluate_handover,
    match_candidates,
)
from app.graph import KnowledgeGraph
from app.harness import run_harness
from app.kb import KnowledgeBase
from app.store import BASE_DIR, Store, append_audit, now_iso, verify_audit

APP_VERSION = "1.1.0"
MAX_BODY_BYTES = 64 * 1024
logger = logging.getLogger("fsg.mvp")
store = Store()
kb = KnowledgeBase(BASE_DIR / "data" / "kb")
graph = KnowledgeGraph(BASE_DIR / "data" / "graph.json", kb)

# 运行指标：内存保留最近 300 次请求，用于响应“快不快、稳不稳”的实测记录。
_metrics_lock = threading.Lock()
_recent: deque = deque(maxlen=300)
_counters: Counter = Counter()
_started_monotonic = time.monotonic()


def _record_request(path: str, status_code: int, elapsed_ms: float) -> None:
    with _metrics_lock:
        _recent.append({"path": path, "status": status_code, "ms": round(elapsed_ms, 1)})
        _counters["total"] += 1
        _counters[f"status:{status_code // 100}xx"] += 1
        if status_code >= 500:
            _counters["errors"] += 1


def latency_summary() -> dict:
    with _metrics_lock:
        samples = sorted(item["ms"] for item in _recent)
        total = _counters.get("total", 0)
        errors = _counters.get("errors", 0)
        by_status = {key.split(":", 1)[1]: value for key, value in _counters.items() if key.startswith("status:")}
    if not samples:
        return {
            "requests_total": 0,
            "errors_total": 0,
            "by_status": {},
            "samples": 0,
            "p50_ms": 0.0,
            "p95_ms": 0.0,
            "max_ms": 0.0,
        }

    def percentile(ratio: float) -> float:
        index = min(len(samples) - 1, int(round(ratio * (len(samples) - 1))))
        return samples[index]

    return {
        "requests_total": total,
        "errors_total": errors,
        "by_status": by_status,
        "samples": len(samples),
        "p50_ms": percentile(0.5),
        "p95_ms": percentile(0.95),
        "max_ms": samples[-1],
    }


# --------------------------------------------------------------------------
# 依赖：认证与权限
# --------------------------------------------------------------------------
def current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="缺少访问令牌，请先登录")
    user = auth.resolve_session(store, authorization.removeprefix("Bearer ").strip())
    if not user:
        raise HTTPException(status_code=401, detail="令牌无效或已过期，请重新登录")
    return user


def require(permission: str):
    def dependency(user: dict = Depends(current_user)) -> dict:
        if not auth.has_perm(user, permission):
            raise HTTPException(status_code=403, detail=f"缺少权限：{permission}")
        return user

    return dependency


def load_ticket(ticket_id: str) -> dict:
    for ticket in store.read()["tickets"]:
        if ticket["id"] == ticket_id:
            return ticket
    raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")


def can_access(user: dict, ticket: dict) -> bool:
    if user["role"] == "saas_admin":
        return True
    if ticket.get("tenant") != user["tenant"]:
        return False
    return auth.has_perm(user, "ticket:read_all") or ticket.get("created_by") == user["username"]


def get_visible_ticket(user: dict, ticket_id: str) -> dict:
    ticket = load_ticket(ticket_id)
    if not can_access(user, ticket):
        raise HTTPException(status_code=403, detail="无权访问该工单（租户或范围不匹配）")
    return ticket


# --------------------------------------------------------------------------
# 请求体
# --------------------------------------------------------------------------
class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=64)


class DemandLine(BaseModel):
    line_id: str | None = Field(default=None, max_length=12)
    role: str = Field(min_length=1, max_length=20)
    need: int = Field(ge=0, le=500)
    available_ready: int = Field(default=0, ge=0, le=500)
    available_training: int = Field(default=0, ge=0, le=500)
    available_no_skill: int = Field(default=0, ge=0, le=500)
    required_cert: str = Field(default="无", max_length=40)
    required_training: str = Field(default="", max_length=60)


class TicketCreate(BaseModel):
    site: str = Field(min_length=1, max_length=40)
    peak: str = Field(min_length=1, max_length=40)
    shift: str = Field(min_length=1, max_length=20)
    tenant: str | None = Field(default=None, max_length=32)
    demand: list[DemandLine] = Field(min_length=1, max_length=10)
    outgoing_lead: str = Field(default="", max_length=20)
    incoming_lead: str = Field(default="", max_length=20)


class ReviewPayload(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str = Field(default="", max_length=300)


class HandoverPayload(BaseModel):
    shift_date: str = Field(default="", max_length=10)
    outgoing_lead: str = Field(default="", max_length=20)
    incoming_lead: str = Field(default="", max_length=20)
    items: dict[str, str]


class AskPayload(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    top_k: int = Field(default=4, ge=1, le=6)
    mode: Literal["extractive", "llm"] = "extractive"


def next_ticket_id(state: dict) -> str:
    prefix = datetime.now().strftime("TK-%Y%m%d-")
    existing = [ticket["id"] for ticket in state["tickets"] if ticket["id"].startswith(prefix)]
    return f"{prefix}{len(existing) + 1:03d}"


def ticket_payload(ticket: dict, user: dict) -> dict:
    analysis = analyze_ticket(ticket)
    handover_check = evaluate_handover(ticket.get("handover", {}))
    is_creator = ticket.get("created_by") == user["username"]
    actions = []
    if ticket["status"] in {"draft", "rejected"} and auth.has_perm(user, "ticket:submit") and (
        is_creator or user["role"] in {"saas_admin", "tenant_admin"}
    ):
        actions.append("submit")
    if (
        ticket["status"] == "submitted"
        and auth.has_perm(user, "ticket:review")
        and not is_creator
    ):
        actions.append("review")
    if ticket["status"] == "approved" and auth.has_perm(user, "ticket:handover") and handover_check["ready"]:
        actions.append("handover")
    return {
        **ticket,
        "status_label": STATUS_LABELS.get(ticket["status"], ticket["status"]),
        "analysis": analysis,
        "handover_check": handover_check,
        "allowed_actions": actions,
    }


app = FastAPI(
    title="仓储高峰补员与班次交接 · 业务核对助手",
    version=APP_VERSION,
    description="课程 MVP：FastAPI + Harness + 知识库 RAG + 知识图谱 + 分层权限",
)


@app.middleware("http")
async def observe_request(request: Request, call_next):
    """记录耗时（X-Process-Time-Ms）并拒绝超大请求体，避免异常输入拖垮服务。"""
    started = time.perf_counter()
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        _record_request(request.url.path, 413, (time.perf_counter() - started) * 1000)
        return JSONResponse(
            status_code=413,
            content={"detail": f"请求体过大（上限 {MAX_BODY_BYTES // 1024}KB），请精简后重试"},
        )
    try:
        response = await call_next(request)
    except Exception:
        _record_request(request.url.path, 500, (time.perf_counter() - started) * 1000)
        raise
    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.1f}"
    _record_request(request.url.path, response.status_code, elapsed_ms)
    return response


def _zh_validation_message(error: dict) -> str:
    """把常见 Pydantic 报错类型翻成中文，避免把英文堆栈丢给用户。"""
    kind = error.get("type", "")
    ctx = error.get("ctx") or {}
    mapping = {
        "missing": "必填",
        "int_parsing": "必须是整数",
        "string_too_short": f"长度至少 {ctx.get('min_length')} 个字符",
        "string_too_long": f"长度最多 {ctx.get('max_length')} 个字符",
        "too_short": f"至少 {ctx.get('min_length')} 项",
        "too_long": f"最多 {ctx.get('max_length')} 项",
        "greater_than_equal": f"不能小于 {ctx.get('ge')}",
        "less_than_equal": f"不能大于 {ctx.get('le')}",
        "literal_error": "取值不在允许范围内",
        "json_invalid": "JSON 格式不合法",
    }
    return mapping.get(kind, error.get("msg", "格式不正确"))


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """把 Pydantic 英文报错翻译成一句可直接给用户看的中文提示。"""
    problems = []
    for error in exc.errors()[:5]:
        location = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
        problems.append(f"{location or '请求体'}：{_zh_validation_message(error)}")
    return JSONResponse(status_code=422, content={"detail": "输入不合法 —— " + "；".join(problems)})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    """兜底异常：返回统一 JSON 而不是白屏，同时把堆栈写进服务日志。"""
    logger.exception("未处理异常：%s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "服务器内部错误，已记录日志；请稍后重试或联系管理员"})


STATIC_DIR = BASE_DIR / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": APP_VERSION,
        "kb_chunks": len(kb.chunks),
        "graph_nodes": len(graph.nodes),
        "kb_dir": kb.kb_dir.relative_to(BASE_DIR).as_posix(),
        "uptime_s": round(time.monotonic() - _started_monotonic, 1),
        "llm": {"enabled": llm.config()["enabled"], "model": llm.config()["model"]},
    }


# --------------------------------------------------------------------------
# 认证
# --------------------------------------------------------------------------
@app.post("/api/auth/login")
def login(payload: LoginPayload):
    user = auth.authenticate(store, payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = auth.create_session(user)
    store.mutate(
        lambda state: append_audit(
            state, user["username"], user["role"], "auth.login", user["username"], {"result": "success"}
        )
    )
    return {"token": token, "user": auth.public_user(user)}


@app.post("/api/auth/logout")
def logout(authorization: str | None = Header(default=None), user: dict = Depends(current_user)):
    if authorization:
        auth.drop_session(authorization.removeprefix("Bearer ").strip())
    store.mutate(
        lambda state: append_audit(state, user["username"], user["role"], "auth.logout", user["username"])
    )
    return {"ok": True}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return {
        "user": auth.public_user(user),
        "permission_labels": auth.PERMISSION_LABELS,
        "role_labels": auth.ROLE_LABELS,
    }


@app.get("/api/users")
def list_users(user: dict = Depends(require("user:manage"))):
    state = store.read()
    return {
        "users": [auth.public_user(item) for item in state["users"]],
        "tenants": sorted({item["tenant"] for item in state["users"]}),
    }


# --------------------------------------------------------------------------
# 工单
# --------------------------------------------------------------------------
@app.get("/api/tickets")
def list_tickets(user: dict = Depends(require("ticket:read"))):
    state = store.read()
    visible = [ticket for ticket in state["tickets"] if can_access(user, ticket)]
    items = []
    for ticket in visible:
        analysis = analyze_ticket(ticket)
        items.append(
            {
                **audit_ticket_view(ticket),
                "readiness": analysis["totals"]["readiness"],
                "coverage_gap": analysis["totals"]["coverage_gap"],
                "overall": analysis["overall"],
            }
        )
    return {"tickets": items, "count": len(items)}


@app.post("/api/tickets", status_code=201)
def create_ticket(payload: TicketCreate, user: dict = Depends(require("ticket:create"))):
    if not payload.demand:
        raise HTTPException(status_code=422, detail="需求单至少需要一行岗位需求")
    tenant = payload.tenant if user["role"] == "saas_admin" and payload.tenant else user["tenant"]
    created = store.mutate(lambda state: _create_ticket(state, payload, user, tenant))
    return ticket_payload(created, user)


def _create_ticket(state: dict, payload: TicketCreate, user: dict, tenant: str) -> dict:
    ticket_id = next_ticket_id(state)
    demand = []
    for index, line in enumerate(payload.demand, start=1):
        demand.append({**line.model_dump(), "line_id": line.line_id or f"L{index}"})
    ticket = {
        "id": ticket_id,
        "tenant": tenant,
        "site": payload.site,
        "peak": payload.peak,
        "shift": payload.shift,
        "status": "draft",
        "created_by": user["username"],
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "demand": demand,
        "handover": {
            "shift_date": "",
            "outgoing_lead": payload.outgoing_lead,
            "incoming_lead": payload.incoming_lead,
            "items": {"unfinished": "", "equipment": "", "risks": "", "confirm": ""},
        },
        "review": {"decision": None, "by": None, "comment": None, "at": None},
        "handover_confirmed": {"by": None, "at": None},
    }
    state["tickets"].append(ticket)
    append_audit(
        state,
        user["username"],
        user["role"],
        "ticket.create",
        ticket_id,
        {"site": ticket["site"], "shift": ticket["shift"], "lines": len(demand)},
    )
    return ticket


@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: str, user: dict = Depends(require("ticket:read"))):
    return ticket_payload(get_visible_ticket(user, ticket_id), user)


@app.post("/api/tickets/{ticket_id}/analyze")
def analyze(ticket_id: str, user: dict = Depends(require("ticket:read"))):
    ticket = get_visible_ticket(user, ticket_id)
    return {
        "analysis": analyze_ticket(ticket),
        "handover_check": evaluate_handover(ticket.get("handover", {})),
    }


@app.get("/api/tickets/{ticket_id}/candidates")
def candidates(ticket_id: str, user: dict = Depends(require("ticket:read"))):
    ticket = get_visible_ticket(user, ticket_id)
    roster = store.read()["roster"]
    return {"candidates": match_candidates(ticket, roster)}


@app.post("/api/tickets/{ticket_id}/submit")
def submit_ticket(ticket_id: str, user: dict = Depends(require("ticket:submit"))):
    ticket = get_visible_ticket(user, ticket_id)
    if ticket["status"] not in {"draft", "rejected"}:
        raise HTTPException(status_code=409, detail=f"当前状态为 {ticket['status']}，不能提交")
    if ticket["created_by"] != user["username"] and user["role"] not in {"saas_admin", "tenant_admin"}:
        raise HTTPException(status_code=403, detail="只有创建人可以提交该工单")
    missing = []
    for field, label in (("site", "仓库"), ("peak", "高峰批次"), ("shift", "班次")):
        if not str(ticket.get(field, "")).strip():
            missing.append(label)
    for line in ticket["demand"]:
        if not line.get("role"):
            missing.append("岗位名称")
        if line.get("need", 0) <= 0:
            missing.append(f"{line.get('role', '未知岗位')} 的需求人数")
        if not str(line.get("required_cert", "")).strip():
            missing.append(f"{line.get('role', '未知岗位')} 的证书条件（没有请写“无”）")
        if not str(line.get("required_training", "")).strip():
            missing.append(f"{line.get('role', '未知岗位')} 的培训条件（没有请写“无”）")
    if missing:
        raise HTTPException(status_code=422, detail="需求单不完整：" + "、".join(dict.fromkeys(missing)))

    def mutate(state: dict) -> dict:
        for item in state["tickets"]:
            if item["id"] == ticket_id:
                before = item["status"]
                item["status"] = "submitted"
                item["updated_at"] = now_iso()
                append_audit(
                    state,
                    user["username"],
                    user["role"],
                    "ticket.submit",
                    ticket_id,
                    {"from": before, "to": "submitted"},
                )
                return item
        raise HTTPException(status_code=404, detail="工单不存在")

    updated = store.mutate(mutate)
    return ticket_payload(updated, user)


@app.post("/api/tickets/{ticket_id}/review")
def review_ticket(ticket_id: str, payload: ReviewPayload, user: dict = Depends(require("ticket:review"))):
    ticket = get_visible_ticket(user, ticket_id)
    if ticket["status"] != "submitted":
        raise HTTPException(status_code=409, detail="只有已提交工单可以审批")
    if ticket["created_by"] == user["username"]:
        raise HTTPException(status_code=409, detail="职责分离：提交人不能审批自己的工单")
    if payload.decision == "rejected" and not payload.comment.strip():
        raise HTTPException(status_code=422, detail="驳回必须填写原因")

    def mutate(state: dict) -> dict:
        for item in state["tickets"]:
            if item["id"] == ticket_id:
                item["status"] = payload.decision
                item["review"] = {
                    "decision": payload.decision,
                    "by": user["username"],
                    "comment": payload.comment,
                    "at": now_iso(),
                }
                item["updated_at"] = now_iso()
                append_audit(
                    state,
                    user["username"],
                    user["role"],
                    "ticket.review",
                    ticket_id,
                    {"decision": payload.decision, "comment": payload.comment},
                )
                return item
        raise HTTPException(status_code=404, detail="工单不存在")

    updated = store.mutate(mutate)
    return ticket_payload(updated, user)


@app.post("/api/tickets/{ticket_id}/handover")
def handover_ticket(ticket_id: str, payload: HandoverPayload, user: dict = Depends(require("ticket:handover"))):
    ticket = get_visible_ticket(user, ticket_id)
    if ticket["status"] != "approved":
        raise HTTPException(status_code=409, detail="只有已审批工单可以发起交接")
    too_long = [key for key, value in payload.items.items() if len(str(value)) > 200]
    if too_long:
        raise HTTPException(status_code=422, detail="交接内容过长（单字段上限 200 字）：" + "、".join(too_long))
    check = evaluate_handover(payload.model_dump())
    if not check["ready"]:
        raise HTTPException(status_code=422, detail=check["message"] + "；缺少：" + "、".join(check["missing"] + check["issues"]))

    def mutate(state: dict) -> dict:
        for item in state["tickets"]:
            if item["id"] == ticket_id:
                item["handover"] = payload.model_dump()
                item["status"] = "handed_over"
                item["handover_confirmed"] = {"by": user["username"], "at": now_iso()}
                item["updated_at"] = now_iso()
                append_audit(
                    state,
                    user["username"],
                    user["role"],
                    "ticket.handover",
                    ticket_id,
                    {"incoming_lead": payload.incoming_lead, "confirm": payload.items.get("confirm")},
                )
                return item
        raise HTTPException(status_code=404, detail="工单不存在")

    updated = store.mutate(mutate)
    return ticket_payload(updated, user)


# --------------------------------------------------------------------------
# 知识库
# --------------------------------------------------------------------------
@app.get("/api/kb/docs")
def kb_docs(user: dict = Depends(require("kb:read"))):
    return {"documents": kb.documents(), "chunks": len(kb.chunks)}


@app.get("/api/kb/search")
def kb_search(q: str = Query(min_length=1, max_length=200), top_k: int = Query(4, ge=1, le=6), user: dict = Depends(require("kb:read"))):
    return {"query": q, "results": kb.search(q, top_k=top_k)}


@app.post("/api/kb/ask")
def kb_ask(payload: AskPayload, user: dict = Depends(require("kb:read"))):
    calls_before = llm.call_count()
    started = time.perf_counter()
    result = kb.ask(payload.query, top_k=payload.top_k, mode=payload.mode)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    # 把本次请求触发的模型调用记录一并返回，页面可同框展示“结果 + 调用日志”。
    if llm.call_count() > calls_before:
        result["llm_call"] = llm.recent_calls(1)[0]
    elif payload.mode == "llm":
        result["llm_call"] = None
    result["elapsed_ms"] = elapsed_ms
    store.mutate(
        lambda state: append_audit(
            state,
            user["username"],
            user["role"],
            "kb.ask",
            "knowledge-base",
            {
                "query": payload.query,
                "mode": payload.mode,
                "engine": result.get("engine", "extractive"),
                "answered": result["answered"],
                "elapsed_ms": elapsed_ms,
                "citations": [item["id"] for item in result["citations"]],
            },
        )
    )
    return result


@app.get("/api/llm/status")
def llm_status(user: dict = Depends(current_user)):
    return llm.status()


@app.get("/api/llm/calls")
def llm_calls(limit: int = Query(20, ge=1, le=100), user: dict = Depends(current_user)):
    """模型调用留痕：时间、模型、耗时、HTTP 状态、回退原因，用于真实调用核验。"""
    return {
        "enabled": llm.config()["enabled"],
        "model": llm.config()["model"],
        "stats": llm.stats(),
        "calls": llm.recent_calls(limit),
    }


@app.get("/api/metrics")
def metrics(user: dict = Depends(current_user)):
    """接口耗时与错误计数，对应“快不快、稳不稳”的实测记录。"""
    return {
        "uptime_s": round(time.monotonic() - _started_monotonic, 1),
        "version": APP_VERSION,
        **latency_summary(),
    }


# --------------------------------------------------------------------------
# 知识图谱 / Wiki
# --------------------------------------------------------------------------
@app.get("/api/graph")
def graph_data(user: dict = Depends(require("graph:read"))):
    return {"overview": graph.overview(), **graph.graph()}


@app.get("/api/wiki")
def wiki_list(q: str = Query("", max_length=40), user: dict = Depends(require("graph:read"))):
    return {"items": graph.list_wiki(q)}


@app.get("/api/wiki/{node_id}")
def wiki_page(node_id: str, user: dict = Depends(require("graph:read"))):
    page = graph.wiki(node_id)
    if not page:
        raise HTTPException(status_code=404, detail=f"词条 {node_id} 不存在")
    return page


# --------------------------------------------------------------------------
# 审计与 Harness
# --------------------------------------------------------------------------
@app.get("/api/audit")
def audit_log(limit: int = Query(50, ge=1, le=500), user: dict = Depends(require("audit:read"))):
    state = store.read()
    records = list(reversed(state["audit"]))[:limit]
    return {
        "records": records,
        "verification": verify_audit(state),
        "total": len(state["audit"]),
    }


@app.get("/api/audit/verify")
def audit_verify(user: dict = Depends(require("audit:read"))):
    return verify_audit(store.read())


@app.get("/api/harness/run")
def harness_run(user: dict = Depends(current_user)):
    result = run_harness(kb, graph, store)
    store.mutate(
        lambda state: append_audit(
            state,
            user["username"],
            user["role"],
            "harness.run",
            "harness",
            {"passed": result["passed"], "score": result["score"], "summary": result["summary"]},
        )
    )
    return result


@app.post("/api/admin/reset")
def reset_demo(user: dict = Depends(require("user:manage"))):
    store.reset()
    return {"ok": True, "message": "演示数据已重置"}
