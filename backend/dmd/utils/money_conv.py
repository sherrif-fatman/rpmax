from decimal import Decimal, ROUND_HALF_UP

PENCE = Decimal("100")
TWOPLACES = Decimal("0.01")

def pence_to_gbp(v):
    """
    v may be int/Decimal/str/None representing pence.
    Returns Decimal pounds to 2dp, or None.
    """
    if v is None:
        return None
    d = Decimal(str(v))
    return (d / PENCE).quantize(TWOPLACES, rounding=ROUND_HALF_UP)