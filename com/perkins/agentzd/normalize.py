# normalize.py
import re

def normalize_phone(raw: str | None) -> str:
    """
    规范化手机号：
    - 去掉空格、横杠、括号、点等分隔符
    - 去掉开头的 +86 / 86
    - 只保留数字，返回 11 位手机号；无法得到合法 11 位则返回 ""
    """
    if not raw:
        return ""

    s = str(raw).strip()
    # 去掉所有非数字字符（保留数字）
    digits = re.sub(r"\D", "", s)

    # 处理国家码：+86 / 86 开头
    if digits.startswith("86") and len(digits) == 13:
        digits = digits[2:]

    # 中国大陆手机号：1 开头，共 11 位
    if len(digits) == 11 and digits.startswith("1"):
        return digits

    # 兜底：如果是 11 位但开头不规范，仍返回数字串，交给工具层/人工判断
    # 阶段2 建议严格一点：不合法就返回空，避免脏槽位
    return ""


def normalize_iccid(raw: str | None) -> str:
    """
    规范化 ICCID：
    - 去空格、横杠
    - 转大写
    - 只保留字母数字（ICCID 通常为纯数字，个别含字母）
    - 长度一般 18~22 位，阶段2 只做清洗，不强制卡死长度
    """
    if not raw:
        return ""

    s = str(raw).strip().upper()
    cleaned = re.sub(r"[^0-9A-Z]", "", s)
    return cleaned


