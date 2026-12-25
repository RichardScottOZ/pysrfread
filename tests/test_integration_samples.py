"""Integration tests against real public government Golden Software Surfer .srf archives.

Skips cleanly when ``srf_samples/`` is not present (e.g. GitHub Actions CI).
Run ``python fetch_srf_samples.py`` to populate ``srf_samples/`` locally.
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from pysrfread import read_srf
from pysrfread.unseen import scan_path

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "srf_samples"

pytestmark = pytest.mark.skipif(
    not SAMPLES_DIR.exists(),
    reason="Public sample corpus not downloaded (run `python fetch_srf_samples.py`)",
)


def _read_dsrb_data(path: Path) -> tuple[int, int, tuple[float, ...]]:
    raw = path.read_bytes()
    assert raw[:4] == b"DSRB"
    pos = 8 + struct.unpack_from("<I", raw, 4)[0]
    nrows = ncols = 0
    vals: tuple[float, ...] = ()
    while pos + 8 <= len(raw):
        sec = raw[pos : pos + 4]
        slen = struct.unpack_from("<I", raw, pos + 4)[0]
        body = raw[pos + 8 : pos + 8 + slen]
        if sec == b"GRID":
            nrows, ncols = struct.unpack_from("<2i", body, 0)
        elif sec == b"DATA":
            vals = struct.unpack(f"<{slen // 8}d", body)
        pos += 8 + slen
    return nrows, ncols, vals


def test_full_corpus_unseen_clean() -> None:
    trk = scan_path(SAMPLES_DIR)
    assert trk.files_scanned >= 14
    assert trk.total_events == 0, trk.format_report()
    assert trk.grid_count >= 14
    assert trk.post_table_count >= 20


def test_qc_gm71061_bit_exact_grids_and_post_witness() -> None:
    srf_p = SAMPLES_DIR / "qc_gm71061__UTM_n1_maps.srf"
    mx_p = SAMPLES_DIR / "qc_gm71061__n1_UTM_Mx_b.grd"
    rho_p = SAMPLES_DIR / "qc_gm71061__n1_UTM_Rho_b.grd"
    dat_p = SAMPLES_DIR / "qc_gm71061__n1_UTM.dat"
    if not all(p.exists() for p in (srf_p, mx_p, rho_p, dat_p)):
        pytest.skip("GM71061 sample or witnesses missing")

    doc = read_srf(srf_p)
    assert doc.header.generation == "surfer9+"
    assert len(doc.grids) == 2
    assert len(doc.post_tables) == 5

    for idx, grd_p in enumerate((mx_p, rho_p)):
        nrows, ncols, wvals = _read_dsrb_data(grd_p)
        g = doc.grids[idx]
        assert (g.nrows, g.ncols) == (nrows, ncols)
        assert tuple(g.values) == wvals

    # Exact row-by-row check of n1_UTM.dat (642 rows x 6 cols)
    t = doc.post_tables[0]
    assert (t.n_rows, t.n_cols) == (642, 6)
    assert (t.x_col, t.y_col) == (2, 3)
    dat_rows = [ln.split() for ln in dat_p.read_text(encoding="latin1").splitlines() if ln.strip()]
    assert len(dat_rows) == t.n_rows
    for r, toks in enumerate(dat_rows):
        for c, tok in enumerate(toks):
            v = t.cell(r, c)
            if r == 0 or c == 0:
                assert str(v) == tok
            else:
                assert abs(float(v) - float(tok)) < 1e-6


def test_qc_gm69115_gen2_bit_exact_grids() -> None:
    for depth in ("100m", "180m"):
        srf_p = SAMPLES_DIR / f"qc_gm69115__{depth}.srf"
        grd_p = SAMPLES_DIR / f"qc_gm69115__{depth}.grd"
        if not (srf_p.exists() and grd_p.exists()):
            pytest.skip(f"GM69115 {depth} missing")
        doc = read_srf(srf_p)
        assert doc.header.generation == "surfer7_8"
        assert len(doc.grids) == 1
        nrows, ncols, wvals = _read_dsrb_data(grd_p)
        g = doc.grids[0]
        assert (g.nrows, g.ncols) == (nrows, ncols) == (100, 100)
        assert tuple(g.values) == wvals


def test_wa_gibb_post_witnesses_and_surfer6_and_nt() -> None:
    gibb_srf = SAMPLES_DIR / "wa_gibb__Gibb_Rock_E70_2793_ground_magnetic_Traverses.srf"
    gibb_dat = SAMPLES_DIR / "wa_gibb__Gibb_Rock_E70_2793_ground_magnetic_stations.dat"
    if gibb_srf.exists() and gibb_dat.exists():
        doc = read_srf(gibb_srf)
        assert len(doc.post_tables) == 1
        pts = doc.post_tables[0].iter_points()
        wpts = [
            tuple(map(float, ln.split(",")[:2]))
            for ln in gibb_dat.read_text(encoding="latin1").splitlines()
            if "," in ln and not ln.strip().startswith('"')
        ]
        assert len(pts) == len(wpts) == 185
        for (x, y, _, _), (wx, wy) in zip(pts, wpts, strict=True):
            assert abs(x - wx) < 1e-9 and abs(y - wy) < 1e-9

    s6_p = SAMPLES_DIR / "vic_el4196_1999__EL4196_G28477_199909_bk_to_h_to_amg.srf"
    if s6_p.exists():
        doc = read_srf(s6_p)
        assert doc.header.generation == "surfer6"
        assert len(doc.grids) == 1
        assert (doc.grids[0].ncols, doc.grids[0].nrows) == (111, 67)
        assert doc.grids[0].n_valid == 7437

    nt_p = SAMPLES_DIR / "nt_29840__ppr010.srf"
    if nt_p.exists():
        doc = read_srf(nt_p)
        assert doc.header.generation == "surfer9+"
        assert len(doc.grids) == 1
        assert (doc.grids[0].ncols, doc.grids[0].nrows) == (52, 100)
