from nhs_odp.models import OdpContractor


def resolve_postcode_to_contractor(postcode: str | None):
    if not postcode:
        return None

    contractor = (
        OdpContractor.objects
        .filter(postcode__iexact=postcode, is_active=True)
        .first()
    )

    if contractor:
        return contractor

    outward = postcode[:-3] if len(postcode) > 3 else postcode

    contractor = (
        OdpContractor.objects
        .filter(postcode__istartswith=outward, is_active=True)
        .first()
    )

    return contractor