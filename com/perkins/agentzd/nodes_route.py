# nodes_route.py
def route_by_intent(state: dict) -> str:
    if not state.get("phone_no") and not state.get("iccid"):
        return "ask_missing"
    return "generate_answer"

def ask_missing(state: dict) -> dict:
    # 阶段2：只追问，不查询、不臆造
    return {
        "messages": [
            ("assistant", "请提供需要查询的手机号或 ICCID（卡背面的长串数字），我帮你核对这张卡的情况。")
        ]
    }
