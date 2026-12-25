"""Clean-room, read-only pure-Python reader for Golden Software Surfer ``.srf`` plot files.

Extracts embedded 2D regular grids (v6 ``float32``, v7/8 ``float64``, v9+ ``GRD_Format``
``float64``) and embedded columnar post-map worksheets (``DL_PostMap``, ``CPostLayerNode``)
with zero mandatory dependencies.
"""

from __future__ import annotations

from ._tracker import UnseenTracker
from .exporters import (
    export_grid_asc,
    export_grid_csv,
    export_grid_geoh5,
    export_grid_parquet,
    export_grid_vti,
    export_post_csv,
    export_post_geojson,
    export_post_parquet,
)
from .reader import (
    DEFAULT_BLANK_VALUE,
    SurferDocument,
    SurferGrid,
    SurferHeader,
    SurferParseWarning,
    SurferPostTable,
    read_srf,
)

__version__ = "0.1.0"
__all__ = [
    "__version__",
    "DEFAULT_BLANK_VALUE",
    "SurferDocument",
    "SurferGrid",
    "SurferHeader",
    "SurferParseWarning",
    "SurferPostTable",
    "UnseenTracker",
    "export_grid_asc",
    "export_grid_csv",
    "export_grid_geoh5",
    "export_grid_parquet",
    "export_grid_vti",
    "export_post_csv",
    "export_post_geojson",
    "export_post_parquet",
    "read_srf",
]
