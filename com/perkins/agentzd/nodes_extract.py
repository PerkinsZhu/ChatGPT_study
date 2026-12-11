# nodes_extract.py
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from schemas import SlotExtraction
from normalize import normalize_phone, normalize_iccid
from prompts import EXTRACT_SYSTEM_PROMPT, build_extract_user_prompt

load_dotenv()  # 入口处调用一次即可，这里重复调用是安全的

WINDOW_MESSAGES = 18  # 8 轮 * 2 + 2 兜底，和滑动窗口保持一致

def _build_llm() -> ChatOpenAI:
    return ChatOpenAI(
        base_url=os.getenv("base_url", ""),
        api_key=os.getenv("api_key", ""),
        model=os.getenv("model", ""),
        temperature=0,
    )

def extract_slots(state: dict) -> dict:
    messages = state.get("messages", [])
    recent = messages[-WINDOW_MESSAGES:]

    llm = _build_llm()
    structured_llm = llm.with_structured_output(SlotExtraction)

    extraction: SlotExtraction = structured_llm.invoke([
        ("system", EXTRACT_SYSTEM_PROMPT),
        ("user", build_extract_user_prompt(recent)),
    ])

    update: dict = {}

    # 新值非空才覆盖，避免空串冲掉已有槽位
    phone = normalize_phone(extraction.phone_no)
    if phone:
        update["phone_no"] = phone

    iccid = normalize_iccid(extraction.iccid)
    if iccid:
        update["iccid"] = iccid

    if extraction.intent:
        update["intent"] = extraction.intent

    if extraction.confirmed_facts:
        # 阶段2：整体覆盖；若要追加，需在 State 用 operator.add reducer
        update["confirmed_facts"] = extraction.confirmed_facts

    # 计算缺失槽位：phone_no / iccid 任一存在即可查询
    has_phone = bool(state.get("phone_no")) or bool(update.get("phone_no"))
    has_iccid = bool(state.get("iccid")) or bool(update.get("iccid"))
    missing = []
    if not has_phone:
        missing.append("phone_no")
    if not has_iccid:
        missing.append("iccid")
    update["missing_slots"] = missing

    return update
