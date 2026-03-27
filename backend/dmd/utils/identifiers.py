#normalises VPPID imported as scientific notation

import re
from decimal import Decimal, InvalidOperation


_DIGITS_ONLY = re.compile(r"^\d+$")


def normalise_vppid(raw: str) -> str:
    """
    Normalise VPPID/VMPP IDs coming from Excel/Sheets.

    Handles:
    - Scientific notation (e.g. 1.08701E+15)
    - Float-style strings (e.g. 12345.0)
    - Commas / stray spaces
    - Returns digits-only string where possible
    """

    if raw is None:
        return ""

    s = str(raw).strip()
    if not s:
        return ""

    # remove commas
    s = s.replace(",", "")

    # already clean digits
    if _DIGITS_ONLY.match(s):
        return s

    # float-like "12345.0"
    if s.endswith(".0") and _DIGITS_ONLY.match(s[:-2]):
        return s[:-2]

    # try scientific / decimal conversion
    try:
        d = Decimal(s)
        s2 = format(d.quantize(Decimal("1")), "f")
        s2 = s2.strip()
        if _DIGITS_ONLY.match(s2):
            return s2
        return s2
    except InvalidOperation:
        # last attempt: strip whitespace
        s2 = re.sub(r"\s+", "", s)
        return s2