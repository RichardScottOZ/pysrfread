"""Clean-room, read-only parser for Golden Software Surfer (``.srf``) plot files.

Supports three Surfer ``.srf`` format generations:
- **Gen 1 (Surfer 6, 1991–1994):** ``b"Surfer Document:"`` banner + embedded
  ``float32`` grids.
- **Gen 2 (Surfer 7/8, ``LS`` format ``300``, ``DL_*`` classes):** embedded
  ``float64`` grids (contour, image, wireframe maps) and columnar post-map
  worksheets (``DL_PostMap``).
- **Gen 3 (Surfer 9+, ``LS`` format ``403+``, ``C*Node`` classes):** embedded
  ``float64`` ``GRD_Format`` grids (surface, contour, image layers) with blank
  value & rotation, and columnar post-map worksheets (``CPostLayerNode``).
"""

from __future__ import annotations

import array
import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._tracker import UnseenTracker

DEFAULT_BLANK_VALUE = 1.70141e38
_BLANK_THRESHOLD = 1.7e38

_MFC_CLASS_RE = re.compile(rb"\xff\xff.{4}[A-Za-z_][A-Za-z0-9_]{2,45}")
_POST_PATH_RE = re.compile(
    rb"[\x03-\xff](?:[A-Za-z]:\\|\\\\|\.\.?\\|/)?[ -~]{2,248}\.(?:dat|DAT|csv|CSV|txt|TXT|xyz|XYZ|xls|XLS|xlsx|XLSX|bln|BLN|slk|SLK|wks|WKS|bna|BNA|dbf|DBF)"
)


@dataclass
class SurferParseWarning:
    """Non-fatal structural warning encountered while reading an ``.srf`` file."""

    code: str
    message: str


@dataclass
class SurferHeader:
    """Top-level Golden Software Surfer ``.srf`` document header."""

    generation: str  # "surfer6", "surfer7_8", "surfer9+"
    format_version: int | None
    app_version: str
    page_bounds_inches: tuple[float, float, float, float] | None
    mfc_classes: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class SurferGrid:
    """Embedded 2D regular grid recovered from a Surfer ``.srf`` plot layer.

    Grid cells are stored in row-major order, **South-to-North** (``iy = 0 .. nrows - 1``)
    and **West-to-East** (``ix = 0 .. ncols - 1``), matching Surfer ``DSRB`` / ``DSBB``
    conventions. Node ``(ix, iy)`` is at flat index ``iy * ncols + ix`` with world
    coordinates ``(x_min + ix * dx, y_min + iy * dy)``.
    """

    index: int
    generation: str  # "gen1_s6", "gen2", "gen3"
    source_path: str
    ncols: int
    nrows: int
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    z_min: float
    z_max: float
    dx: float
    dy: float
    blank_value: float
    rotation: float
    dtype: str  # "float64" or "float32"
    values: array.array
    offset: int = 0

    @property
    def n_cells(self) -> int:
        return self.ncols * self.nrows

    def _is_blank(self, v: float) -> bool:
        if not math.isfinite(v):
            return True
        if abs(self.blank_value) >= _BLANK_THRESHOLD:
            return v >= _BLANK_THRESHOLD
        return math.isclose(v, self.blank_value, rel_tol=1e-6, abs_tol=1e-9)

    @property
    def n_blank(self) -> int:
        return sum(1 for v in self.values if self._is_blank(v))

    @property
    def n_valid(self) -> int:
        return len(self.values) - self.n_blank

    @property
    def x_coords(self) -> list[float]:
        return [self.x_min + ix * self.dx for ix in range(self.ncols)]

    @property
    def y_coords(self) -> list[float]:
        return [self.y_min + iy * self.dy for iy in range(self.nrows)]

    def value_at(self, ix: int, iy: int, *, blank_as_nan: bool = True) -> float:
        if not (0 <= ix < self.ncols and 0 <= iy < self.nrows):
            raise IndexError(f"Grid index ({ix}, {iy}) out of bounds for ({self.ncols}, {self.nrows})")
        v = float(self.values[iy * self.ncols + ix])
        if blank_as_nan and self._is_blank(v):
            return math.nan
        return v

    def sample(self, x: float, y: float) -> float | None:
        """Bilinearly interpolate the grid at world coordinates ``(x, y)``."""
        if not (self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max):
            return None
        if self.dx <= 0.0 or self.dy <= 0.0 or self.ncols == 0 or self.nrows == 0:
            return None
        fx = (x - self.x_min) / self.dx
        fy = (y - self.y_min) / self.dy
        ix0 = min(int(math.floor(fx)), self.ncols - 1)
        iy0 = min(int(math.floor(fy)), self.nrows - 1)
        ix1 = min(ix0 + 1, self.ncols - 1)
        iy1 = min(iy0 + 1, self.nrows - 1)
        tx = fx - ix0
        ty = fy - iy0

        z00 = self.value_at(ix0, iy0)
        z10 = self.value_at(ix1, iy0)
        z01 = self.value_at(ix0, iy1)
        z11 = self.value_at(ix1, iy1)
        if any(math.isnan(z) for z in (z00, z10, z01, z11)):
            return None
        return float(
            (1.0 - tx) * (1.0 - ty) * z00
            + tx * (1.0 - ty) * z10
            + (1.0 - tx) * ty * z01
            + tx * ty * z11
        )

    def to_numpy(self, *, blank_as_nan: bool = True) -> Any:
        """Return a 2D NumPy array of shape ``(nrows, ncols)`` (row 0 = South, ``y_min``)."""
        import numpy as np

        dt = np.float64 if self.dtype == "float64" else np.float32
        arr = np.asarray(self.values, dtype=dt).reshape((self.nrows, self.ncols)).copy()
        if blank_as_nan:
            if abs(self.blank_value) >= _BLANK_THRESHOLD:
                arr[arr >= _BLANK_THRESHOLD] = np.nan
            else:
                arr[np.isclose(arr, self.blank_value, rtol=1e-6, atol=1e-9)] = np.nan
        return arr


@dataclass
class SurferPostTable:
    """Embedded columnar worksheet table recovered from a ``DL_PostMap`` or ``CPostLayerNode``."""

    index: int
    source_path: str
    n_rows: int
    n_cols: int
    columns: list[list[Any]]
    col_ranges: list[tuple[int, int]]
    col_stats: list[tuple[float, float]]
    x_col: int | None = None
    y_col: int | None = None
    label_col: int | None = None
    bounds: tuple[float, float, float, float] | None = None  # (x_min, x_max, y_min, y_max)
    offset: int = 0

    def cell(self, row: int, col: int) -> Any:
        """Return cell value at 0-based ``(row, col)``, or ``None`` if empty/out of column range."""
        if not (0 <= col < self.n_cols and 0 <= row < self.n_rows):
            return None
        fr, lr = self.col_ranges[col]
        if row < fr or row > lr:
            return None
        idx = row - fr
        cvals = self.columns[col]
        return cvals[idx] if 0 <= idx < len(cvals) else None

    def has_header_row(self) -> bool:
        """Heuristically check if row 0 is a string header row (e.g. ``LINE, STN, GRID_X, ...``)."""
        if self.n_rows < 2:
            return False
        row0 = [self.cell(0, c) for c in range(self.n_cols)]
        non_empty = [v for v in row0 if v is not None]
        if not non_empty:
            return False
        return all(isinstance(v, str) for v in non_empty)

    def column_names(self) -> list[str]:
        """Return column names from row 0 if it is a header row, else ``col_0..col_k``."""
        if self.has_header_row():
            names: list[str] = []
            seen: dict[str, int] = {}
            for c in range(self.n_cols):
                raw = self.cell(0, c)
                base = str(raw).strip() if raw is not None and str(raw).strip() else f"col_{c}"
                cnt = seen.get(base, 0)
                seen[base] = cnt + 1
                names.append(base if cnt == 0 else f"{base}_{cnt}")
            return names
        return [f"col_{c}" for c in range(self.n_cols)]

    def iter_rows(self, *, skip_header: bool = False) -> list[list[Any]]:
        """Materialize the worksheet as dense ``list[list[Any]]`` rows."""
        start = 1 if (skip_header and self.has_header_row()) else 0
        return [[self.cell(r, c) for c in range(self.n_cols)] for r in range(start, self.n_rows)]

    def iter_points(self) -> list[tuple[float, float, str | None, dict[str, Any]]]:
        """Extract georeferenced ``(x, y, label, props)`` tuples using decoded ``x_col`` / ``y_col``."""
        xc = self.x_col if self.x_col is not None else 0
        yc = self.y_col if self.y_col is not None else 1
        if xc < 0 or yc < 0 or xc >= self.n_cols or yc >= self.n_cols:
            return []
        names = self.column_names()
        start = 1 if self.has_header_row() else 0
        out: list[tuple[float, float, str | None, dict[str, Any]]] = []
        for r in range(start, self.n_rows):
            xv = self.cell(r, xc)
            yv = self.cell(r, yc)
            if not (isinstance(xv, (int, float)) and isinstance(yv, (int, float))):
                continue
            if not (math.isfinite(xv) and math.isfinite(yv)):
                continue
            lbl_val = self.cell(r, self.label_col) if (self.label_col is not None and 0 <= self.label_col < self.n_cols) else None
            lbl = None if lbl_val is None else str(lbl_val)
            props = {names[c]: self.cell(r, c) for c in range(self.n_cols) if self.cell(r, c) is not None}
            out.append((float(xv), float(yv), lbl, props))
        return out


@dataclass
class SurferDocument:
    """Decoded Golden Software Surfer ``.srf`` plot document."""

    header: SurferHeader
    grids: list[SurferGrid] = field(default_factory=list)
    post_tables: list[SurferPostTable] = field(default_factory=list)
    warnings: list[SurferParseWarning] = field(default_factory=list)


def _read_mfc_cstring(buf: bytes | memoryview, pos: int) -> tuple[str, int] | None:
    """Decode an MFC ``CString`` length-prefixed string starting at ``pos``."""
    n = len(buf)
    if pos >= n:
        return None
    b0 = buf[pos]
    pos += 1
    if b0 == 0xFF:
        if pos + 2 > n:
            return None
        ln = struct.unpack_from("<H", buf, pos)[0]
        pos += 2
        if ln == 0xFFFE:
            if pos >= n:
                return None
            b1 = buf[pos]
            pos += 1
            if b1 == 0xFF:
                if pos + 2 > n:
                    return None
                ln = struct.unpack_from("<H", buf, pos)[0]
                pos += 2
            else:
                ln = b1
            if pos + ln * 2 > n:
                return None
            return bytes(buf[pos : pos + ln * 2]).decode("utf-16-le", errors="replace"), pos + ln * 2
        if ln == 0xFFFF:
            if pos + 4 > n:
                return None
            ln = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
    else:
        ln = b0
    if pos + ln > n:
        return None
    return bytes(buf[pos : pos + ln]).decode("latin1", errors="replace"), pos + ln


def _parse_header(raw: bytes, tracker: UnseenTracker | None = None) -> SurferHeader:
    if raw.startswith(b"Surfer Document:"):
        banner = raw[:64].split(b"\x1a", 1)[0].decode("latin1", errors="replace").strip()
        ls_pos = raw.find(b"LS", 0x40, 0x80)
        fmt_ver = struct.unpack_from("<H", raw, ls_pos + 2)[0] if ls_pos >= 0 and ls_pos + 4 <= len(raw) else None
        return SurferHeader(
            generation="surfer6",
            format_version=fmt_ver,
            app_version=banner,
            page_bounds_inches=None,
            mfc_classes=[],
        )

    if len(raw) >= 24 and raw[:2] == b"LS":
        fmt_ver, maj, minv, build = struct.unpack_from("<HBBH", raw, 2)
        x0, y0, x1, y1 = struct.unpack_from("<4i", raw, 8)
        page_in = (x0 / 1000.0, y0 / 1000.0, x1 / 1000.0, y1 / 1000.0)
        gen = "surfer9+" if fmt_ver >= 400 else "surfer7_8"
        classes: list[tuple[str, int]] = []
        for m in _MFC_CLASS_RE.finditer(raw):
            off = m.start()
            schema, clen = struct.unpack_from("<2H", raw, off + 2)
            if 3 <= clen <= 64 and off + 6 + clen <= len(raw):
                cn = raw[off + 6 : off + 6 + clen]
                if all(32 <= b < 127 for b in cn):
                    classes.append((cn.decode("ascii"), schema))
        return SurferHeader(
            generation=gen,
            format_version=fmt_ver,
            app_version=f"{maj}.{minv}.{build}",
            page_bounds_inches=page_in,
            mfc_classes=classes,
        )

    if tracker is not None:
        tracker.record("unknown_magic", raw[:4].hex())
    raise ValueError(f"Not a Golden Software Surfer .srf file (magic={raw[:16]!r})")


def _decode_f64_array(raw: bytes, offset: int, count: int) -> array.array:
    arr = array.array("d")
    arr.frombytes(raw[offset : offset + count * 8])
    return arr


def _decode_f32_array(raw: bytes, offset: int, count: int) -> array.array:
    arr = array.array("f")
    arr.frombytes(raw[offset : offset + count * 4])
    return arr


def _extract_grids(raw: bytes, tracker: UnseenTracker | None = None) -> tuple[list[SurferGrid], list[tuple[int, int]]]:
    grids: list[SurferGrid] = []
    used: list[tuple[int, int]] = []

    def overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in used)

    # 1. Gen 3 (Surfer 9+): 0x0a + "GRD_Format" preceded by 0x60 bytes: <2I 8d I 2d I
    for m in re.finditer(rb"\x0aGRD_Format", raw):
        hdr_pos = m.start() - 0x60
        if hdr_pos < 0 or overlaps(hdr_pos, m.end()):
            continue
        ncols, nrows = struct.unpack_from("<2I", raw, hdr_pos)
        x_min, x_max, y_min, y_max, z_min, z_max, dx, dy = struct.unpack_from("<8d", raw, hdr_pos + 8)
        gver = struct.unpack_from("<I", raw, hdr_pos + 72)[0]
        blank, rot = struct.unpack_from("<2d", raw, hdr_pos + 76)
        if not (1 <= ncols <= 50000 and 1 <= nrows <= 50000 and gver in (6, 7)):
            continue
        res = _read_mfc_cstring(raw, m.end() + 2)
        if res is None:
            continue
        src_path, pos = res
        if pos >= len(raw):
            continue
        has_data = raw[pos]
        pos += 1
        if has_data not in (0, 1):
            continue
        n_cells = ncols * nrows
        data_len = n_cells * 8 if has_data else 0
        if pos + data_len > len(raw):
            continue
        vals = _decode_f64_array(raw, pos, n_cells) if has_data else array.array("d")
        used.append((hdr_pos, pos + data_len))
        grids.append(
            SurferGrid(
                index=len(grids),
                generation="gen3",
                source_path=src_path,
                ncols=ncols,
                nrows=nrows,
                x_min=x_min,
                x_max=x_max,
                y_min=y_min,
                y_max=y_max,
                z_min=z_min,
                z_max=z_max,
                dx=dx,
                dy=dy,
                blank_value=blank,
                rotation=rot,
                dtype="float64",
                values=vals,
                offset=hdr_pos,
            )
        )

    # 2. Gen 2 (Surfer 7/8): <2I (ncols, nrows) 8d <I 6> <CString path> <B has_data> <f64[]>
    for m in re.finditer(rb"\x06\x00\x00\x00", raw):
        hdr_pos = m.start() - 72
        if hdr_pos < 0 or overlaps(hdr_pos, m.end()):
            continue
        ncols, nrows = struct.unpack_from("<2I", raw, hdr_pos)
        if not (2 <= ncols <= 50000 and 2 <= nrows <= 50000):
            continue
        x_min, x_max, y_min, y_max, z_min, z_max, dx, dy = struct.unpack_from("<8d", raw, hdr_pos + 8)
        if not all(math.isfinite(v) for v in (x_min, x_max, y_min, y_max, z_min, z_max, dx, dy)):
            continue
        if dx <= 0.0 or dy <= 0.0 or x_max <= x_min or y_max <= y_min:
            continue
        exp_x = (ncols - 1) * dx
        exp_y = (nrows - 1) * dy
        if abs((x_max - x_min) - exp_x) > max(1e-2, 1e-3 * abs(exp_x)):
            continue
        if abs((y_max - y_min) - exp_y) > max(1e-2, 1e-3 * abs(exp_y)):
            continue
        res = _read_mfc_cstring(raw, m.end())
        if res is None:
            continue
        src_path, pos = res
        if pos >= len(raw):
            continue
        has_data = raw[pos]
        if has_data not in (0, 1):
            continue
        pos += 1
        n_cells = ncols * nrows
        data_len = n_cells * 8 if has_data else 0
        if pos + data_len > len(raw):
            continue
        vals = _decode_f64_array(raw, pos, n_cells) if has_data else array.array("d")
        used.append((hdr_pos, pos + data_len))
        grids.append(
            SurferGrid(
                index=len(grids),
                generation="gen2",
                source_path=src_path,
                ncols=ncols,
                nrows=nrows,
                x_min=x_min,
                x_max=x_max,
                y_min=y_min,
                y_max=y_max,
                z_min=z_min,
                z_max=z_max,
                dx=dx,
                dy=dy,
                blank_value=DEFAULT_BLANK_VALUE,
                rotation=0.0,
                dtype="float64",
                values=vals,
                offset=hdr_pos,
            )
        )

    # 3. Gen 1 (Surfer 6, 1991-1994): <H plen> <path.GRD> <2H ncols,nrows> <6d bounds> ... <f32[]>
    if raw.startswith(b"Surfer Document:"):
        for m in re.finditer(rb"\.[Gg][Rr][Dd]", raw):
            hdr_pos = m.end()
            if hdr_pos + 52 > len(raw) or overlaps(hdr_pos, hdr_pos + 52):
                continue
            ncols, nrows = struct.unpack_from("<2H", raw, hdr_pos)
            x_min, x_max, y_min, y_max, z_min, z_max = struct.unpack_from("<6d", raw, hdr_pos + 4)
            if not (2 <= ncols <= 20000 and 2 <= nrows <= 20000):
                continue
            if not all(math.isfinite(v) for v in (x_min, x_max, y_min, y_max, z_min, z_max)):
                continue
            if x_max <= x_min or y_max <= y_min:
                continue
            src_path = ""
            for plen in range(5, 260):
                p0 = m.end() - plen
                if p0 >= 2 and struct.unpack_from("<H", raw, p0 - 2)[0] == plen:
                    cand = raw[p0 : m.end()]
                    if all(32 <= b < 127 for b in cand):
                        src_path = cand.decode("latin1")
                        break
            n_cells = ncols * nrows
            data_off: int | None = None
            lo = z_min - max(1e-2, 1e-4 * abs(z_max - z_min))
            hi = z_max + max(1e-2, 1e-4 * abs(z_max - z_min))
            limit = min(len(raw) - n_cells * 4, hdr_pos + 16384)
            for off in range(hdr_pos + 52, max(hdr_pos + 52, limit + 1)):
                v0 = struct.unpack_from("<f", raw, off)[0]
                if not ((lo <= v0 <= hi) or v0 >= _BLANK_THRESHOLD):
                    continue
                cand_arr = _decode_f32_array(raw, off, n_cells)
                if all((lo <= v <= hi) or v >= _BLANK_THRESHOLD for v in cand_arr):
                    data_off = off
                    vals_f32 = cand_arr
                    break
            if data_off is not None:
                used.append((hdr_pos, data_off + n_cells * 4))
                grids.append(
                    SurferGrid(
                        index=len(grids),
                        generation="gen1_s6",
                        source_path=src_path,
                        ncols=ncols,
                        nrows=nrows,
                        x_min=x_min,
                        x_max=x_max,
                        y_min=y_min,
                        y_max=y_max,
                        z_min=z_min,
                        z_max=z_max,
                        dx=(x_max - x_min) / (ncols - 1),
                        dy=(y_max - y_min) / (nrows - 1),
                        blank_value=DEFAULT_BLANK_VALUE,
                        rotation=0.0,
                        dtype="float32",
                        values=vals_f32,
                        offset=hdr_pos,
                    )
                )
            elif tracker is not None:
                tracker.record("s6_grid_no_data", f"{ncols}x{nrows}")

    grids.sort(key=lambda g: g.offset)
    for i, g in enumerate(grids):
        g.index = i
    return grids, used


def _try_parse_post_table(
    raw: bytes,
    hdr_pos: int,
    tracker: UnseenTracker | None = None,
) -> tuple[SurferPostTable, int] | None:
    """Attempt to parse a Surfer columnar post-map worksheet at ``hdr_pos``."""
    if hdr_pos < 0 or hdr_pos + 14 > len(raw):
        return None
    max_col, max_row, n_cols = struct.unpack_from("<3I", raw, hdr_pos)
    if not (1 <= n_cols <= 512 and max_col + 1 == n_cols and max_row < 5_000_000):
        return None
    res = _read_mfc_cstring(raw, hdr_pos + 12)
    if res is None:
        return None
    src_path, pos = res
    if not src_path or not all(32 <= ord(ch) < 127 for ch in src_path):
        return None

    columns: list[list[Any]] = []
    col_ranges: list[tuple[int, int]] = []
    col_stats: list[tuple[float, float]] = []

    for _ci in range(n_cols):
        if pos + 28 > len(raw):
            return None
        fr, lr = struct.unpack_from("<2I", raw, pos)
        cmin, cmax = struct.unpack_from("<2d", raw, pos + 8)
        plen = struct.unpack_from("<I", raw, pos + 24)[0]
        pos += 28
        if fr == 0xFFFFFFFF or lr == 0xFFFFFFFF:
            n_cells = 0
        elif fr <= lr <= max_row + 1:
            n_cells = lr - fr + 1
        else:
            return None
        if plen > 50_000_000 or pos + n_cells * 9 + plen > len(raw):
            return None

        cells_raw = raw[pos : pos + n_cells * 9]
        pos += n_cells * 9
        pool = raw[pos : pos + plen]
        pos += plen

        col_vals: list[Any] = []
        for r in range(n_cells):
            off = r * 9
            tag = cells_raw[off]
            if tag == 0:
                col_vals.append(None)
            elif tag == 1:
                col_vals.append(struct.unpack_from("<d", cells_raw, off + 1)[0])
            elif tag == 2:
                soff = struct.unpack_from("<I", cells_raw, off + 1)[0]
                if soff > plen:
                    return None
                end = pool.find(b"\x00", soff)
                s = pool[soff : end if end >= 0 else plen].decode("latin1", errors="replace")
                col_vals.append(s)
            else:
                if tracker is not None:
                    tracker.record("post_unknown_cell_tag", f"tag={tag}")
                return None
        columns.append(col_vals)
        col_ranges.append((fr, lr) if n_cells > 0 else (1, 0))
        col_stats.append((cmin, cmax))

    # Optional trailing post-layer metadata: <H path_len> <path> <H flags> <4d x_min,y_max,x_max,y_min> <6h col_map>
    x_col: int | None = None
    y_col: int | None = None
    label_col: int | None = None
    bounds: tuple[float, float, float, float] | None = None
    if pos + 2 <= len(raw):
        plen2 = struct.unpack_from("<H", raw, pos)[0]
        if 0 < plen2 <= 512 and pos + 2 + plen2 + 46 <= len(raw):
            meta_off = pos + 2 + plen2 + 2
            bx_min, by_max, bx_max, by_min = struct.unpack_from("<4d", raw, meta_off)
            if all(math.isfinite(v) for v in (bx_min, by_max, bx_max, by_min)) and bx_max >= bx_min and by_max >= by_min:
                bounds = (bx_min, bx_max, by_min, by_max)
                xc, yc, _sym, lc, _ac, _hc = struct.unpack_from("<6h", raw, meta_off + 32)
                if 0 <= xc < n_cols and 0 <= yc < n_cols:
                    x_col, y_col = xc, yc
                if 0 <= lc < n_cols:
                    label_col = lc

    tbl = SurferPostTable(
        index=0,
        source_path=src_path,
        n_rows=max_row + 1,
        n_cols=n_cols,
        columns=columns,
        col_ranges=col_ranges,
        col_stats=col_stats,
        x_col=x_col,
        y_col=y_col,
        label_col=label_col,
        bounds=bounds,
        offset=hdr_pos,
    )
    return tbl, pos


def _extract_post_tables(
    raw: bytes,
    excluded_ranges: list[tuple[int, int]],
    tracker: UnseenTracker | None = None,
) -> list[SurferPostTable]:
    tables: list[SurferPostTable] = []
    used = list(excluded_ranges)

    def overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in used)

    candidate_offsets: list[int] = []
    # 1. Explicit class anchors (first occurrence in MFC stream)
    for tag, delta in ((b"DL_PostMap", 0x27), (b"CPostLayerNode", 0x43)):
        p0 = 0
        while True:
            k = raw.find(tag, p0)
            if k < 0:
                break
            candidate_offsets.append(k + delta)
            p0 = k + 1

    # 2. Structural path-anchor scan (captures MFC back-referenced 2nd..Nth post tables)
    for m in _POST_PATH_RE.finditer(raw):
        str_pos = m.start()
        if str_pos >= 12 and raw[str_pos] == m.end() - (str_pos + 1):
            candidate_offsets.append(str_pos - 12)

    for hdr_pos in sorted(set(candidate_offsets)):
        if overlaps(hdr_pos, hdr_pos + 16):
            continue
        parsed = _try_parse_post_table(raw, hdr_pos, tracker=tracker)
        if parsed is not None:
            tbl, end_pos = parsed
            used.append((hdr_pos, end_pos))
            tables.append(tbl)

    tables.sort(key=lambda t: t.offset)
    for i, t in enumerate(tables):
        t.index = i
    return tables


def read_srf(path: str | Path, tracker: UnseenTracker | None = None) -> SurferDocument:
    """Read a Golden Software Surfer ``.srf`` plot file (v6, v7/8, or v9+)."""
    raw = Path(path).read_bytes()
    header = _parse_header(raw, tracker=tracker)
    grids, grid_ranges = _extract_grids(raw, tracker=tracker)
    post_tables = _extract_post_tables(raw, grid_ranges, tracker=tracker)

    if tracker is not None:
        tracker.count_file(header.generation, grids=len(grids), post_tables=len(post_tables))

    return SurferDocument(
        header=header,
        grids=grids,
        post_tables=post_tables,
        warnings=[],
    )
