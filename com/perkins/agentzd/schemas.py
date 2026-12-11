# schemas.py
from pydantic import BaseModel, Field

class SlotExtraction(BaseModel):
    """槽位抽取结果：只抽取，不回答业务问题。"""
    phone_no: str = Field(
        default="",
        description="用户明确说出的手机号（原样即可，系统会规范化）；没有则为空字符串",
    )
    iccid: str = Field(
        default="",
        description="用户明确说出的 ICCID/卡背面串号；没有则为空字符串",
    )
    intent: str = Field(
        default="other",
        description=(
            "意图枚举：query_status(查卡状态)、bind_error(绑定异常)、"
            "report_error(上报数据错误)、unbind(解绑)、rebind(重新绑定)、other(其他)"
        ),
    )
    confirmed_facts: list[str] = Field(
        default_factory=list,
        description="本轮用户明确确认的客观事实，每条一句话；不要写入推测",
    )
