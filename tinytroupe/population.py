"""Locate the persona population shipped with this fork."""

from __future__ import annotations

import os
from pathlib import Path


def population_root() -> Path | None:
    """Directory that contains the ``*.agent.json`` trees.

    ``PERSONA_POPULATION`` wins. A git checkout uses ``populations/`` beside
    the package. An installed copy uses ``bundled_populations``, which the
    wheel build copies in.
    """
    override = os.environ.get("PERSONA_POPULATION")
    if override:
        chosen = Path(override)
        if chosen.is_dir():
            return chosen
    checkout = Path(__file__).resolve().parents[1] / "populations"
    if checkout.is_dir():
        return checkout
    bundled = Path(__file__).resolve().parent / "bundled_populations"
    if bundled.is_dir():
        return bundled
    return None
