import re
from decimal import Decimal, ROUND_HALF_UP


def escape_like(value: str) -> str:
    cleaned = (value or "").strip()
    return cleaned.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")



def normalize_phone(phone: str) -> str:
    raw = (phone or "").strip()
    # keep leading +, digits only otherwise
    has_plus = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    return f"+{digits}" if has_plus else digits


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def slug_or_none(value: str | None) -> str | None:
    if value is None:
        return None
    v = value.strip()
    return v or None
