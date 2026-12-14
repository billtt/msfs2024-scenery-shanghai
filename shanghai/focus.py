"""Bind the named snapshot profiles to deterministic mesh generators."""

from . import airside as airport
from . import bund

DRAW = {
    "lions": bund.lions,
    "lester": bund.lester,
    "annex": bund.annex,
    "ming": bund.home,
    "sunac": bund.home,
    "club": bund.club,
    "ascott": bund.ascott,
    "adoor": bund.ascott,
    "oval": bund.oval,
    "site91": bund.site91,
    "raffles": bund.raffles,
    "aia": bund.aia,
    "theatre": bund.theatre,
    "soho": airport.soho,
    "hub": airport.shopping,
    "arena": airport.arena,
    "cordis": airport.hotel,
    "work": airport.glazed,
    "mall": airport.shopping,
    "sofitel": airport.sofitel,
    "indigo": airport.hotel,
    "hotel": airport.hotel,
    "hyatt": airport.hotel,
    "ftz": airport.glazed,
    "ftz_w": airport.glazed,
    "atour": airport.hotel,
    "inn": airport.hotel,
    "east": airport.east,
    "duty": airport.duty,
    "depot": airport.warehouse,
    "freight": airport.warehouse,
}


def draw(mesh, model):
    DRAW[model["focus"]](mesh, model)
