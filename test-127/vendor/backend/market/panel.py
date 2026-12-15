"""Minimal Panel shim for the vendored repo modules (test #41).

The repo's real Panel (backend/market/panel.py) pulls in the market store
and Yahoo layers. The vendored edgar.py/language.py use Panel only as a
type annotation (edgar) and for .dates/.tickers attribute access
(language.tone_features). This shim provides exactly that surface.
Vendored for test #41 (sentiment implementation) — NOT the repo's Panel.
"""
from dataclasses import dataclass

import numpy as np


@dataclass
class Panel:
    dates: np.ndarray  # datetime64[D] session calendar
    tickers: list  # column names, in panel order
