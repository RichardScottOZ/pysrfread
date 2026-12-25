# Golden Software Surfer `.srf` Format Notes (Clean-Room)

All structural specifications below were derived strictly by inspecting publicly archived statutory government mineral-exploration `.srf` files (Québec MERN EXAMINE, WA DMIRS WAMEX, NT GEMIS, VIC GSV) and cross-validating against companion open-format `.grd` and `.dat` witnesses.

---

## 1. Document Header Generations

### 1A. Gen 1 — Surfer 6 (`1991–1994`)
- `0x00..0x3F`: ASCII banner `"Surfer Document:  Copyright Golden Software Inc. 1991-1994\x1a\x00..."`.
- `0x50`: Embedded `LS\x03\x00` plot stream followed by font (`Ft`), marker (`Mt`), and `0xABCD` object tree sections.

### 1B. Gen 2 (Surfer 7/8) & Gen 3 (Surfer 9+) — `LS` MFC `CArchive` Plot Stream
| Offset | Type | Field | Observed Values |
| :--- | :--- | :--- | :--- |
| `0x00..0x01` | `2s` | `magic` | `b"LS"` |
| `0x02..0x03` | `<H` | `format_version` | `300` (`0x012C`, Surfer 7/8 `DL_*`), `403` (`0x0193`, Surfer 9+ `C*Node`) |
| `0x04..0x07` | `<BBH` | `major, minor, build` | e.g. `8.0.5120`, `8.6.9984`, `9.8.669`, `9.11.947` |
| `0x08..0x17` | `<4i` | `page_rect_mils` | `(left, bottom, right, top)` in `0.001`-inch units (e.g. `(-5846, -4134, 5847, 4134)` = A4 landscape) |

Following document-level font/line-style tables, `0xABCD` introduces an MFC `CArchive` serialized scene-graph tree (`0xFFFF <u16 schema> <u16 name_len> <ASCII class_name>`, with subsequent instances referencing the class table via bit-15 back-references `0x8001..0x80FF`, and child lists closed by `0xABCE`):
- **Gen 2 (`fmt=300`):** `DL_MapFrame`, `DL_ContourMap`, `DL_ImageMap`, `DL_PostMap`, `DL_ColorScale`, `DL_Axis`, `DL_Scale`, `DL_Polyline`, `DL_Solid`, `DL_Marker`, `DL_Text`.
- **Gen 3 (`fmt=403+`):** `CCompositeNode`, `CMapFrameNode`, `CSurfaceNode`, `CContourLayerNode`, `CPostLayerNode`, `CColorScaleNode`, `CAxisNode`, `CTextNode`, `CStockFillPattern`.

---

## 2. Embedded 2D Grids

All grids store cells in **row-major, South-to-North (`iy = 0 .. nrows - 1`), West-to-East (`ix = 0 .. ncols - 1`)** order (`flat_idx = iy * ncols + ix`), identical to Surfer's standalone `DSRB` / `DSBB` grid ordering.

### 2A. Gen 2 (`fmt=300`, `DL_ContourMap` / `DL_ImageMap` / etc.)
| Rel. Offset | Type | Field |
| :--- | :--- | :--- |
| `+0x00` | `<2I` | `ncols`, `nrows` |
| `+0x08` | `<8d` | `x_min`, `x_max`, `y_min`, `y_max`, `z_min`, `z_max`, `dx`, `dy` |
| `+0x48` | `<I` | `grid_version` (`6`) |
| `+0x4C` | `CString` | `source_path` (MFC length-prefixed Latin-1 string) |
| next | `<B` | `has_data` (`1` = grid payload follows) |
| next | `<(ncols*nrows)d` | Raw little-endian `float64` grid values (`>= 1.70141e+38` = blank/nodata) |

### 2B. Gen 3 (`fmt=403+`, `CSurfaceNode` / `CContourLayerNode` / etc.)
| Rel. Offset | Type | Field |
| :--- | :--- | :--- |
| `+0x00` | `<2I` | `ncols`, `nrows` |
| `+0x08` | `<8d` | `x_min`, `x_max`, `y_min`, `y_max`, `z_min`, `z_max`, `dx`, `dy` |
| `+0x48` | `<I` | `grid_version` (`6`) |
| `+0x4C` | `<d` | `blank_value` (typically `1.70141e+38`) |
| `+0x54` | `<d` | `rotation` (degrees, typically `0.0`) |
| `+0x5C` | `<I` | Format descriptor count (`2`) |
| `+0x60` | `CString` | `"GRD_Format"` (`\x0aGRD_Format`) |
| `+0x6B` | `2B` | Format flags (e.g. `0x01 0x33`) |
| `+0x6D` | `CString` | `source_path` |
| next | `<B` | `has_data` (`1` = grid payload follows) |
| next | `<(ncols*nrows)d` | Raw little-endian `float64` grid values |

### 2C. Gen 1 (Surfer 6, `1991–1994`)
- `<H path_len>` + ASCII `.GRD` path immediately followed by `<2H (ncols, nrows)>` and `<6d (x_min, x_max, y_min, y_max, z_min, z_max)>` (identical to Surfer 6 `DSBB`).
- Following the contour-level header, `ncols * nrows` little-endian `float32` (`<f`) grid values (`>= 1.70141e+38` = blank).

---

## 3. Embedded Columnar Post-Map Worksheets (`DL_PostMap` & `CPostLayerNode`)

Both Gen 2 and Gen 3 serialize post-map tables with the exact same columnar layout:

### Table Header
| Rel. Offset | Type | Field |
| :--- | :--- | :--- |
| `+0x00` | `<I` | `max_col` (`n_cols - 1`) |
| `+0x04` | `<I` | `max_row` (`n_rows - 1`) |
| `+0x08` | `<I` | `n_cols` |
| `+0x0C` | `CString` | `source_path` (original `.dat`, `.xls`, `.txt`, `.csv`, etc.) |

### Repeated `n_cols` Column Blocks
| Rel. Offset | Type | Field |
| :--- | :--- | :--- |
| `+0x00` | `<2I` | `first_row`, `last_row` (`0xFFFFFFFF` if empty; else `n_cells = last_row - first_row + 1`) |
| `+0x08` | `<2d` | `col_min`, `col_max` (`+DBL_MAX / -DBL_MAX` if no numeric cells) |
| `+0x18` | `<I` | `string_pool_len` (byte length of NUL-terminated string pool) |
| `+0x1C` | `n_cells × 9 B` | Tagged cell array: byte 0 = `0x00` (empty), `0x01` (`<d` float64 in bytes 1..8), or `0x02` (`<I` byte offset into string pool in bytes 1..4) |
| next | `string_pool_len B` | Concatenated NUL-terminated Latin-1 strings |

### Trailing Post-Layer Column Mapping Metadata
Immediately after the last column block:
- `<H path_len>` + `source_path` bytes
- `<H flags>` (`0x0001` Gen 2, `0x0041` Gen 3)
- `<4d (x_min, y_max, x_max, y_min)>` posted coordinate bounds
- `<6h (x_col, y_col, sym_ver, label_col, angle_col, height_col)>` — 0-based column indices (`-1` if unused)
