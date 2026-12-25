"""Open-format exporters for decoded Golden Software Surfer ``.srf`` grids and post tables."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from .reader import SurferGrid, SurferPostTable


def export_grid_asc(grid: SurferGrid, path: str | Path, *, nodata: float = -9999.0) -> Path:
    """Export a ``SurferGrid`` to an Esri ASCII Grid (``.asc``) with zero dependencies.

    Rows are written North-to-South (``iy = nrows - 1`` down to ``0``) using
    ``xllcenter`` / ``yllcenter``.
    """
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    nodata_str = f"{nodata:g}"
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"ncols         {grid.ncols}\n")
        f.write(f"nrows         {grid.nrows}\n")
        f.write(f"xllcenter     {grid.x_min:.6f}\n")
        f.write(f"yllcenter     {grid.y_min:.6f}\n")
        if math.isclose(grid.dx, grid.dy, rel_tol=1e-6, abs_tol=1e-9):
            f.write(f"cellsize      {grid.dx:.6f}\n")
        else:
            f.write(f"dx            {grid.dx:.6f}\n")
            f.write(f"dy            {grid.dy:.6f}\n")
        f.write(f"NODATA_value  {nodata_str}\n")
        for iy in range(grid.nrows - 1, -1, -1):
            base = iy * grid.ncols
            tokens = [
                nodata_str if grid._is_blank(float(grid.values[base + ix])) else f"{float(grid.values[base + ix]):.8g}"
                for ix in range(grid.ncols)
            ]
            f.write(" ".join(tokens) + "\n")
    return out


def export_grid_csv(grid: SurferGrid, path: str | Path, *, include_blank: bool = False) -> Path:
    """Export a ``SurferGrid`` to ``x,y,z`` CSV."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["x", "y", "z"])
        for iy in range(grid.nrows):
            y = grid.y_min + iy * grid.dy
            base = iy * grid.ncols
            for ix in range(grid.ncols):
                v = float(grid.values[base + ix])
                if grid._is_blank(v):
                    if include_blank:
                        w.writerow([grid.x_min + ix * grid.dx, y, ""])
                    continue
                w.writerow([grid.x_min + ix * grid.dx, y, v])
    return out


def export_grid_parquet(grid: SurferGrid, path: str | Path, *, include_blank: bool = False) -> Path:
    """Export a ``SurferGrid`` to Apache Parquet (requires ``numpy`` and ``pyarrow``)."""
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    xs = grid.x_min + np.arange(grid.ncols, dtype=np.float64) * grid.dx
    ys = grid.y_min + np.arange(grid.nrows, dtype=np.float64) * grid.dy
    xx, yy = np.meshgrid(xs, ys)
    zz = grid.to_numpy(blank_as_nan=True)
    mask = np.ones_like(zz, dtype=bool) if include_blank else np.isfinite(zz)
    pq.write_table(pa.table({"x": xx[mask], "y": yy[mask], "z": zz[mask]}), str(out))
    return out


def export_grid_vti(grid: SurferGrid, path: str | Path) -> Path:
    """Export a ``SurferGrid`` to VTK ImageData (``.vti``, requires ``numpy`` and ``pyvista``)."""
    import numpy as np
    import pyvista as pv

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    zz = grid.to_numpy(blank_as_nan=True)
    img = pv.ImageData(dimensions=(grid.ncols, grid.nrows, 1), spacing=(grid.dx, grid.dy, 1.0), origin=(grid.x_min, grid.y_min, 0.0))
    img.point_data["value"] = np.asarray(zz, dtype=np.float64).ravel(order="C")
    img.save(str(out))
    return out


def export_grid_geoh5(grid: SurferGrid, path: str | Path, *, name: str | None = None) -> Path:
    """Export a ``SurferGrid`` to a Geoscience ANALYST ``Grid2D`` (``.geoh5``)."""
    import numpy as np
    from geoh5py.objects import Grid2D
    from geoh5py.workspace import Workspace

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    zz = grid.to_numpy(blank_as_nan=True)
    gname = name or (Path(grid.source_path).stem if grid.source_path else f"grid_{grid.index}")
    with Workspace.create(str(out)) as ws:
        obj = Grid2D.create(
            ws,
            name=gname,
            origin=np.array([grid.x_min - 0.5 * grid.dx, grid.y_min - 0.5 * grid.dy, 0.0], dtype=np.float64),
            u_cell_size=float(grid.dx),
            v_cell_size=float(grid.dy),
            u_count=grid.ncols,
            v_count=grid.nrows,
        )
        obj.add_data({"value": {"values": np.asarray(zz, dtype=np.float32).ravel(order="C")}})
    return out


def export_post_csv(table: SurferPostTable, path: str | Path) -> Path:
    """Export an embedded ``SurferPostTable`` worksheet to CSV (zero dependencies)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for row in table.iter_rows(skip_header=False):
            w.writerow(["" if v is None else v for v in row])
    return out


def export_post_parquet(table: SurferPostTable, path: str | Path) -> Path:
    """Export an embedded ``SurferPostTable`` to Parquet (requires ``pyarrow``)."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    names = table.column_names()
    rows = table.iter_rows(skip_header=table.has_header_row())
    data: dict[str, list[object]] = {}
    for c, name in enumerate(names):
        col = [r[c] for r in rows]
        # Normalize mixed string/float columns cleanly for Arrow
        types = {type(v) for v in col if v is not None}
        if len(types) > 1:
            col = [None if v is None else str(v) for v in col]
        data[name] = col
    pq.write_table(pa.table(data), str(out))
    return out


def export_post_geojson(table: SurferPostTable, path: str | Path) -> Path:
    """Export georeferenced points from a ``SurferPostTable`` to GeoJSON (zero dependencies)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    features = []
    for x, y, lbl, props in table.iter_points():
        feat_props = dict(props)
        if lbl is not None and "_label" not in feat_props:
            feat_props["_label"] = lbl
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [x, y]},
                "properties": feat_props,
            }
        )
    fc = {"type": "FeatureCollection", "features": features}
    out.write_text(json.dumps(fc, indent=2), encoding="utf-8")
    return out
