"""CI-safe offline synthetic unit tests for pysrfread (zero external files required)."""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

from pysrfread import (
    DEFAULT_BLANK_VALUE,
    UnseenTracker,
    export_grid_asc,
    export_grid_csv,
    export_post_csv,
    export_post_geojson,
    read_srf,
)
from pysrfread.cli import main as cli_main
from pysrfread.unseen import scan_path


def _cstr(s: str) -> bytes:
    enc = s.encode("latin1")
    assert len(enc) < 255
    return bytes([len(enc)]) + enc


def _build_post_table_bytes(
    src_path: str,
    columns: list[list[str | float | None]],
    x_col: int = 0,
    y_col: int = 1,
    label_col: int = -1,
) -> bytes:
    n_cols = len(columns)
    n_rows = max(len(c) for c in columns)
    out = bytearray(struct.pack("<3I", n_cols - 1, n_rows - 1, n_cols))
    out.extend(_cstr(src_path))
    for col in columns:
        pool = bytearray()
        cells = bytearray()
        nums = [v for v in col if isinstance(v, (int, float))]
        cmin = min(nums) if nums else 1.7976931348623157e308
        cmax = max(nums) if nums else -1.7976931348623157e308
        for v in col:
            if v is None:
                cells.extend(b"\x00" + b"\x00" * 8)
            elif isinstance(v, (int, float)):
                cells.extend(b"\x01" + struct.pack("<d", float(v)))
            else:
                soff = len(pool)
                pool.extend(v.encode("latin1") + b"\x00")
                cells.extend(b"\x02" + struct.pack("<2I", soff, 0))
        out.extend(struct.pack("<2I2dI", 0, len(col) - 1, cmin, cmax, len(pool)))
        out.extend(cells)
        out.extend(pool)
    # Trailing metadata: <H path_len> <path> <H flags> <4d x_min,y_max,x_max,y_min> <6h col_map>
    pb = src_path.encode("latin1")
    out.extend(struct.pack("<H", len(pb)) + pb + struct.pack("<H", 0x0041))
    xs = [float(v) for v in columns[x_col] if isinstance(v, (int, float))]
    ys = [float(v) for v in columns[y_col] if isinstance(v, (int, float))]
    out.extend(struct.pack("<4d", min(xs), max(ys), max(xs), min(ys)))
    out.extend(struct.pack("<6h", x_col, y_col, 2, label_col, -1, -1))
    return bytes(out)


def _build_gen3_srf() -> bytes:
    """Synthesize a Surfer 9+ (LS fmt=403) .srf with 1 GRD_Format grid + 1 CPostLayerNode."""
    buf = bytearray()
    buf.extend(b"LS" + struct.pack("<HBBH4i", 403, 9, 11, 947, -5846, -4134, 5847, 4134))
    buf.extend(b"\x00" * 16 + b"\xcd\xab\x16\x00\x00\x00\x01\x00")
    buf.extend(b"\xff\xff\x01\x00\x0d\x00CMapFrameNode")
    buf.extend(b"\xff\xff\x01\x00\x11\x00CContourLayerNode")
    buf.extend(b"\x00" * 16)

    # Embedded Gen 3 grid: 3x2 (ncols=3, nrows=2)
    ncols, nrows = 3, 2
    x_min, x_max, y_min, y_max = 500000.0, 500020.0, 7000000.0, 7000010.0
    vals = [10.0, 20.0, 30.0, 40.0, 50.0, DEFAULT_BLANK_VALUE]
    buf.extend(struct.pack("<2I8dI2dI", ncols, nrows, x_min, x_max, y_min, y_max, 10.0, 50.0, 10.0, 10.0, 6, DEFAULT_BLANK_VALUE, 0.0, 2))
    buf.extend(_cstr("GRD_Format") + b"\x01\x33" + _cstr(r"C:\SECRET_MINE\synth.grd") + b"\x01")
    buf.extend(struct.pack("<6d", *vals))

    # Embedded CPostLayerNode table
    buf.extend(b"\xff\xff\x01\x00\x0e\x00CPostLayerNode" + b"\x00" * (0x43 - len("CPostLayerNode")))
    buf.extend(
        _build_post_table_bytes(
            r"C:\SECRET_MINE\stations.dat",
            [
                ["BHID", "DH01", "DH02"],
                ["EAST", 500005.0, 500015.0],
                ["NORTH", 7000005.0, 7000008.0],
                ["AU_PPM", 1.25, None],
            ],
            x_col=1,
            y_col=2,
            label_col=0,
        )
    )
    return bytes(buf)


def _build_gen2_srf() -> bytes:
    """Synthesize a Surfer 7/8 (LS fmt=300) .srf with 1 DL_ContourMap grid."""
    buf = bytearray()
    buf.extend(b"LS" + struct.pack("<HBBH4i", 300, 8, 6, 9984, -5846, -4134, 5847, 4134))
    buf.extend(b"\x00" * 16 + b"\xcd\xab\x06\x00\x00\x00\x01\x00")
    buf.extend(b"\xff\xff\x01\x00\x0d\x00DL_ContourMap" + b"\x00" * 12)
    ncols, nrows = 2, 2
    vals = [1.5, 2.5, 3.5, 4.5]
    buf.extend(struct.pack("<2I8dI", ncols, nrows, 100.0, 110.0, 200.0, 210.0, 1.5, 4.5, 10.0, 10.0, 6))
    buf.extend(_cstr(r"D:\data\slice.grd") + b"\x01" + struct.pack("<4d", *vals))
    return bytes(buf)


def _build_gen1_srf() -> bytes:
    """Synthesize a Surfer 6 (1991-1994) .srf with 1 embedded float32 grid."""
    buf = bytearray(b"Surfer Document:  Copyright Golden Software Inc. 1991-1994\x1a\x00" + b"\x00" * 22)
    buf.extend(b"LS\x03\x00" + b"\x00" * 32)
    path = b"C:\\WINSURF\\SYNTH.GRD"
    buf.extend(struct.pack("<H", len(path)) + path)
    buf.extend(struct.pack("<2H6d", 2, 2, 1000.0, 1010.0, 2000.0, 2010.0, 50.0, 60.0))
    buf.extend(b"\x00" * 40)
    buf.extend(struct.pack("<4f", 50.0, 52.0, 58.0, 60.0))
    return bytes(buf)


def test_gen3_grid_post_exporters_cli_and_privacy(tmp_path: Path) -> None:
    p = tmp_path / "SECRET_PROJECT.srf"
    p.write_bytes(_build_gen3_srf())

    trk = UnseenTracker()
    doc = read_srf(p, tracker=trk)
    assert doc.header.generation == "surfer9+"
    assert doc.header.format_version == 403
    assert doc.header.app_version == "9.11.947"
    assert len(doc.grids) == 1
    assert len(doc.post_tables) == 1
    assert trk.total_events == 0

    g = doc.grids[0]
    assert g.ncols == 3 and g.nrows == 2
    assert g.n_valid == 5 and g.n_blank == 1
    assert math.isclose(g.value_at(0, 0), 10.0)
    assert math.isnan(g.value_at(2, 1))
    # Bilinear interpolation in active cell [0..1, 0..1]: avg of (10,20,40,50) = 30
    assert math.isclose(g.sample(500005.0, 7000005.0) or 0.0, 30.0)
    # Cell touching blank corner (2, 1) returns None
    assert g.sample(500015.0, 7000005.0) is None

    t = doc.post_tables[0]
    assert t.n_rows == 3 and t.n_cols == 4
    assert t.x_col == 1 and t.y_col == 2 and t.label_col == 0
    assert t.column_names() == ["BHID", "EAST", "NORTH", "AU_PPM"]
    pts = t.iter_points()
    assert len(pts) == 2
    assert pts[0][0] == 500005.0 and pts[0][1] == 7000005.0 and pts[0][2] == "DH01"

    # Zero-dependency exporters
    asc = export_grid_asc(g, tmp_path / "out.asc", nodata=-9999.0)
    asc_lines = asc.read_text(encoding="utf-8").splitlines()
    assert asc_lines[6].split() == ["40", "50", "-9999"]
    assert asc_lines[7].split() == ["10", "20", "30"]

    gcsv = export_grid_csv(g, tmp_path / "grid.csv")
    assert len(gcsv.read_text(encoding="utf-8").splitlines()) == 6  # header + 5 valid

    pcsv = export_post_csv(t, tmp_path / "post.csv")
    assert len(pcsv.read_text(encoding="utf-8").splitlines()) == 3

    gj = export_post_geojson(t, tmp_path / "post.geojson")
    fc = json.loads(gj.read_text(encoding="utf-8"))
    assert len(fc["features"]) == 2
    assert fc["features"][0]["geometry"]["coordinates"] == [500005.0, 7000005.0]
    assert fc["features"][0]["properties"]["BHID"] == "DH01"

    # CLI smoke test
    assert cli_main(["info", str(p)]) == 0
    out_dir = tmp_path / "cli_out"
    assert cli_main(["convert", str(p), "-o", str(out_dir), "--grid-format", "asc", "--post-format", "geojson"]) == 0
    assert len(list(out_dir.glob("*.asc"))) == 1
    assert len(list(out_dir.glob("*.geojson"))) == 1

    # Privacy guarantee: unseen report must never echo filenames, paths, or values
    scan_trk = scan_path(tmp_path)
    report = scan_trk.format_report()
    for forbidden in ("SECRET", "DH01", "500005", "7000005", "stations.dat"):
        assert forbidden not in report
    assert "CLEAN" in report


def test_gen2_and_gen1_synthetic(tmp_path: Path) -> None:
    p2 = tmp_path / "v8.srf"
    p2.write_bytes(_build_gen2_srf())
    d2 = read_srf(p2)
    assert d2.header.generation == "surfer7_8"
    assert len(d2.grids) == 1
    assert math.isclose(d2.grids[0].value_at(1, 1), 4.5)

    p1 = tmp_path / "v6.srf"
    p1.write_bytes(_build_gen1_srf())
    d1 = read_srf(p1)
    assert d1.header.generation == "surfer6"
    assert len(d1.grids) == 1
    assert d1.grids[0].dtype == "float32"
    assert math.isclose(d1.grids[0].value_at(0, 0), 50.0)
    assert math.isclose(d1.grids[0].value_at(1, 1), 60.0)
