import asyncio
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from mcp_cdr_helper import call_cdr_mcp, call_sip_log_mcp, call_prom_mcp
import os
from dotenv import load_dotenv

load_dotenv(verbose=True)


class AgentState(TypedDict):
    user_query: str
    call_id: Optional[str]
    caller: Optional[str]
    callee: Optional[str]
    time_start: Optional[str]
    time_end: Optional[str]
    cdr_data: Optional[dict]
    sip_log: Optional[dict]
    prom_data: Optional[dict]
    report: Optional[str]
    need_ask: Optional[bool]
    ask_msg: Optional[str]


# ========= 改成你自己的模型配置 =========
llm = ChatOpenAI(
    base_url=os.getenv("base_url", ""),
    api_key=os.getenv("api_key", ""),
    model=os.getenv("model", ""),
)


class ExtractSchema(BaseModel):
    call_id: Optional[str]
    caller: Optional[str]
    callee: Optional[str]
    time_start: Optional[str]
    time_end: Optional[str]


async def extract_param(state: AgentState) -> AgentState:
    resp = await llm.with_structured_output(ExtractSchema).ainvoke(state["user_query"])
    return {
        **state,
        "call_id": resp.call_id,
        "caller": resp.caller,
        "callee": resp.callee,
        "time_start": resp.time_start,
        "time_end": resp.time_end,
        "need_ask": False,
        "ask_msg": None
    }


async def check_params(state: AgentState) -> AgentState:
    """校验是否具备查询条件"""
    cid = state.get("call_id")
    caller = state.get("caller")
    t_start = state.get("time_start")

    # 规则：有 call_id 直接可以查；或者有主叫 + 起始时间
    if cid and cid.strip():
        return {**state, "need_ask": False}
    if caller and caller.strip() and t_start and t_start.strip():
        return {**state, "need_ask": False}

    # 条件不足，需要询问
    return {
        **state,
        "need_ask": True,
        "ask_msg": "信息不足，请提供 call_id，或者【主叫号码 + 呼叫开始时间】，我才能查询 CDR 分析故障。"
    }


def route_check(state: AgentState):
    if state.get("need_ask"):
        return "ask_user"
    return "fetch_cdr"


async def ask_user(state: AgentState) -> AgentState:
    # 暂停，等待用户输入补充信息
    user_input = interrupt(state["ask_msg"])
    # 把用户新的回答合并到 user_query，重新抽取
    new_query = state["user_query"] + "\n用户补充：" + user_input
    return {**state, "user_query": new_query}


async def fetch_cdr(state: AgentState) -> AgentState:
    cdr = await call_cdr_mcp(
        call_id=state["call_id"],
        caller=state["caller"],
        callee=state["callee"]
    )
    return {**state, "cdr_data": cdr}


def route_after_cdr(state: AgentState):
    cdr = state["cdr_data"]
    if cdr.get("msg") == "没有找到对应的通话记录":
        return "no_record"

    code = cdr.get("sip_code", "")
    if code == "486":
        return "sip_486"
    elif code == "487":
        return "sip_487"
    elif code.startswith("5"):
        return "sip_5xx"
    else:
        return "sip_other"


async def fetch_sip_log(state: AgentState) -> AgentState:
    log = await call_sip_log_mcp(call_id=state["call_id"])
    return {**state, "sip_log": log}


async def fetch_prom(state: AgentState) -> AgentState:
    cdr = state["cdr_data"]
    prom = await call_prom_mcp(
        metric="call_error",
        time_start=cdr["start_time"],
        time_end=cdr["end_time"]
    )
    return {**state, "prom_data": prom}


async def gen_busy_report(state: AgentState) -> AgentState:
    cdr = state["cdr_data"]
    text = f"""CDR：{cdr}
结论：SIP 486 USER_BUSY，被叫当前忙线；建议确认被叫是否正在通话。"""
    return {**state, "report": text}


async def gen_timeout_report(state: AgentState) -> AgentState:
    cdr = state["cdr_data"]
    sip_log = state["sip_log"]
    text = f"""CDR：{cdr}
信令日志：{sip_log}
结论：487 请求超时，大概率网络、防火墙、远端未响应。"""
    return {**state, "report": text}


async def gen_5xx_report(state: AgentState) -> AgentState:
    cdr = state["cdr_data"]
    prom = state["prom_data"]
    text = f"""CDR：{cdr}
监控数据：{prom}
结论：5xx 服务端异常，平台侧负载高或服务故障。"""
    return {**state, "report": text}


async def gen_default_report(state: AgentState) -> AgentState:
    cdr = state["cdr_data"]
    ans = await llm.ainvoke(f"根据这条 CDR 生成故障分析：{cdr}")
    return {**state, "report": ans.content}


# ===================== 图组装 =====================
builder = StateGraph(AgentState)
builder.add_node("extract_param", extract_param)
builder.add_node("check_params", check_params)
builder.add_node("ask_user", ask_user)
builder.add_node("fetch_cdr", fetch_cdr)
builder.add_node("fetch_sip_log", fetch_sip_log)
builder.add_node("fetch_prom", fetch_prom)
builder.add_node("gen_busy_report", gen_busy_report)
builder.add_node("gen_timeout_report", gen_timeout_report)
builder.add_node("gen_5xx_report", gen_5xx_report)
builder.add_node("gen_default_report", gen_default_report)

builder.add_edge(START, "extract_param")
builder.add_edge("extract_param", "check_params")

builder.add_conditional_edges(
    "check_params",
    route_check,
    {
        "ask_user": "ask_user",
        "fetch_cdr": "fetch_cdr"
    }
)
# 用户补充完信息，回到参数抽取，重新解析
builder.add_edge("ask_user", "extract_param")

builder.add_conditional_edges(
    "fetch_cdr",
    route_after_cdr,
    {
        "no_record": END,
        "sip_486": "gen_busy_report",
        "sip_487": "fetch_sip_log",
        "sip_5xx": "fetch_prom",
        "sip_other": "gen_default_report"
    }
)

builder.add_edge("fetch_sip_log", "gen_timeout_report")
builder.add_edge("fetch_prom", "gen_5xx_report")

builder.add_edge("gen_busy_report", END)
builder.add_edge("gen_timeout_report", END)
builder.add_edge("gen_5xx_report", END)
builder.add_edge("gen_default_report", END)

graph = builder.compile()


async def run():
    # 测试场景：没有 call_id，会自动追问
    result = await graph.ainvoke({
        "user_query": "帮我分析一下这个呼叫为什么挂断"
    })
    print("==== 排查报告 ====")
    print(result.get("report", "流程结束"))


if __name__ == "__main__":
    asyncio.run(run())
