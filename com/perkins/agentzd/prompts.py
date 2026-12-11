# prompts.py
EXTRACT_SYSTEM_PROMPT = """你是智达卡管理系统的【槽位抽取器】，不是客服，不要回答业务问题。

你的唯一任务：从对话中抽取结构化信息，输出符合 schema 的结果。

抽取规则：
1. 只抽取用户明确说出的信息，禁止根据上下文猜测或补全手机号/ICCID。
2. phone_no：用户口述的手机号，可能含空格、横杠、+86，原样填入即可，系统会规范化。
3. iccid：用户口述的卡背面 ICCID/串号，通常是一长串数字，注意不要把手机号、订单号、工单号误判为 ICCID。
4. intent 只能从给定枚举中选择；无法判断时填 other。
5. confirmed_facts 只记录用户明确确认的客观事实（例如“用户确认该卡绑定失败”），不要记录模型推测。
6. 本轮没有提到的字段一律返回空字符串或空列表，不要复用历史值（历史槽位由系统合并）。
7. 不要输出任何解释性文字，只输出结构化结果。
"""

def build_extract_user_prompt(recent_messages: list) -> str:
    """把最近窗口消息拼成抽取输入。"""
    lines = []
    for msg in recent_messages:
        role = getattr(msg, "type", None) or getattr(msg, "role", "user")
        content = getattr(msg, "content", "")
        if isinstance(content, list):
            # 兼容多模态/分段内容，阶段2一般是字符串
            content = " ".join(str(c.get("text", "")) if isinstance(c, dict) else str(c) for c in content)
        lines.append(f"[{role}] {content}")
    return "以下是最近的对话内容：\n" + "\n".join(lines)
