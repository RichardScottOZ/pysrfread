# pysrfread — Clean-Room Golden Software Surfer `.srf` Reader

> [!IMPORTANT]
> **Clean-Room & Non-Affiliation Notice**
>
> `pysrfread` is an independent, **clean-room**, **read-only** open-source Python library for extracting embedded 2D grids and columnar post-map datasets from **Golden Software Surfer** `.srf` plot files (Surfer 6, Surfer 7/8, and Surfer 9+) archived in public government mineral-exploration repositories.
>
> - **Not affiliated with or endorsed by Golden Software.** "Golden Software" and "Surfer" are trademarks of Golden Software, LLC.
> - **Zero proprietary software or code used.** All format documentation and parsing logic were derived strictly by inspecting publicly archived statutory government exploration filings (Québec MERN EXAMINE, Western Australia DMIRS WAMEX, Northern Territory GEMIS, Geological Survey of Victoria GSV) and cross-validating against paired `.grd`/`.dat` witnesses — with no Golden Software installation, SDK, binaries, or decompilation.
> - **Strictly read-only.** This repository reads public `.srf` plot archives and exports recovered scientific data to open formats (`.asc`, `.csv`, `.parquet`, `.geojson`, `.vti`, `.geoh5`); it does not write or modify proprietary `.srf` or `.grd` files.
> - **No warranties / archival & interoperability use only.** Provided under the MIT License as-is for data preservation, geoscientific research, and open-data interoperability.
>
> *Note:* Standalone Surfer `.grd` grid files (v6 `DSBB`, v7 `DSRB`, ASCII `DSAA`) are already natively supported by **GDAL** (`GSBG`, `GS7BG`, `GSAG`). `pysrfread` specifically recovers grids and post-map tables **embedded inside `.srf` plot files**, which are often the only surviving copy of a survey in historical exploration reports.

---

## Visual Showcase (Recovered Directly From Public Government `.srf` Plot Files)

1. **Top-Left — Surfer 9+ (`LS` fmt 403, QC EXAMINE GM71061 `UTM_n1_maps.srf`):** Embedded `475×484` chargeability grid (`n1_UTM_Mx_b.grd`, **229,900 / 229,900** exact bit-for-bit `float64` cells) overlaid with **641** survey stations recovered from the embedded `CPostLayerNode` worksheet (`n1_UTM.dat`, **0 mismatches**, `0.000000000` error).
2. **Top-Right — Surfer 9+ (`LS` fmt 403, NT GEMIS EL29840 `ppr010.srf`):** Ground-magnetics `52×100` `CSurfaceNode` (`GRD_Format`) grid recovered from a ZIP archive where the standalone `.grd` file was **never archived**.
3. **Bottom-Left — Surfer 7/8 (`LS` fmt 300, QC EXAMINE GM69115 `100m.srf`):** Embedded `100×100` 3D-inversion depth slice (`100m.grd`, **10,000 / 10,000** exact bit-for-bit `float64` cells) overlaid with 56 embedded station coordinates (`G2l1only.txt`).
4. **Bottom-Right — Surfer 6 (1999, VIC GSV EL4196 `EL4196_G28477_199909_bk_to_h_to_amg.srf`):** Vintage 1999 Surfer 6 `111×67` `float32` aeromagnetic grid (`BK-H-AMG.GRD`, **7,437 / 7,437** valid cells) recovered directly from the `.srf` plot.

![Golden Software Surfer .srf recovery and witness validation showcase](examples/figures/surfer_srf_showcase.png)

---

## Supported Surfer `.srf` Generations & Verification Status

| Generation | Magic / Format | Embedded Data Recovered | Verified Public Corpus | Open Export Targets |
| :--- | :--- | :--- | :--- | :--- |
| **Surfer 6 (1991–1994)** | `Surfer Document:` + `LS` v3 | Embedded `float32` regular grids (`ncols×nrows`, X/Y/Z bounds, source path) | 1 file (VIC GSV 1999, `111×67` mag grid) | `.asc`, `.csv`, `.parquet`, `.vti`, `.geoh5` |
| **Surfer 7 / 8** | `LS` `fmt=300` (`DL_*` MFC classes) | Embedded `float64` grids (`DL_ContourMap`, `DL_ImageMap`, `DL_WireframeMap`) + columnar post-map worksheets (`DL_PostMap`) with `(x_col, y_col, label_col)` | 9 files (WA WAMEX + QC EXAMINE; **100% bit-exact** vs `100m.grd`, `180m.grd`, `stations.dat`, `line_1/2.dat`) | `.asc`, `.csv`, `.parquet`, `.geojson`, `.vti`, `.geoh5` |
| **Surfer 9+** | `LS` `fmt=403+` (`C*Node` MFC classes) | Embedded `float64` `GRD_Format` grids (`CSurfaceNode`, `CContourLayerNode`, `CImageLayerNode`, incl. blank value & rotation) + columnar post-map worksheets (`CPostLayerNode`) | 4 files (NT GEMIS + QC EXAMINE; **459,800/459,800** bit-exact vs `n1_UTM_Mx_b.grd` & `Rho_b.grd`; **642×6** `0.0` err vs `n1_UTM.dat`) | `.asc`, `.csv`, `.parquet`, `.geojson`, `.vti`, `.geoh5` |

Full clean-room byte-level format notes live in [`FORMATS.md`](FORMATS.md) and public archive provenance in [`docs/provenance.md`](docs/provenance.md).

---

## Installation

Pure Python (`>=3.10`) with **zero mandatory dependencies** for core reading and `.asc`/`.csv`/`.geojson` export:

```bash
git clone https://github.com/RichardScottOZ/pysrfread.git
cd pysrfread
pip install -e .
```

For optional `.parquet`, `.vti`, and `.geoh5` exports and test tooling:

```bash
pip install -e ".[export,dev]"
```

---

## Python API Quick Start

```python
from pysrfread import export_grid_asc, export_post_geojson, read_srf

doc = read_srf("srf_samples/qc_gm71061__UTM_n1_maps.srf")
print(doc.header.generation, doc.header.app_version, len(doc.grids), "grids,", len(doc.post_tables), "tables")

# Inspect & export an embedded 2D grid
g = doc.grids[0]
print(g.ncols, "x", g.nrows, "z:", g.z_min, "..", g.z_max, "src:", g.source_path)
val = g.sample(639500.0, 5546000.0)
export_grid_asc(g, "out/mx_grid.asc")

# Inspect & export an embedded post-map worksheet (e.g. stations / drillhole collars)
t = doc.post_tables[0]
print(t.n_rows, "rows x", t.n_cols, "cols, headers:", t.column_names())
export_post_geojson(t, "out/stations.geojson")
```

---

## CLI Runbook

```bash
# 1. Inspect embedded grids & post-map tables inside any .srf file(s)
pysrfread info srf_samples/*.srf

# 2. Extract all embedded grids (to Esri .asc, .csv, .parquet, .vti, or .geoh5)
#    and post-map worksheets (to .csv, .parquet, or .geojson)
pysrfread convert srf_samples/qc_gm71061__UTM_n1_maps.srf -o out/ --grid-format asc --post-format geojson

# 3. Privacy-safe structural anomaly scan (never prints filenames, paths, or values)
python -m pysrfread.unseen srf_samples/
```

---

## Development & Testing

```bash
ruff check .
pytest -v
```

`tests/test_synthetic.py` runs completely offline with zero external files (used in GitHub Actions CI). Run `python fetch_srf_samples.py` to populate `srf_samples/` locally for `tests/test_integration_samples.py`.

---

## Related Open-Source Geological & Geophysical Format Readers

- [`pylfread`](https://github.com/RichardScottOZ/pylfread) — Clean-room reader for Leapfrog `.lfview` / `.lfm` / `.msh`
- [`pymmread`](https://github.com/RichardScottOZ/pymmread) — Clean-room reader for Micromine `.dat`, `.str`, `.tridb`, `.mmbm`, `.mmbdf`, `.svy`, `.mmgrd`
- [`pysrread`](https://github.com/RichardScottOZ/pysrread) — Clean-room reader for GEOVIA Surpac `.str`, `.dtm`, and `.mdl`
- [`pyvnread`](https://github.com/RichardScottOZ/pyvnread) — Clean-room reader for Maptek Vulcan `.00t`, `.bmf`, `.isis`, `.srg`/`.sfg`/`.tkg`/`.tpg` grids, `.arch_d`, `.dg1`
- [`pyfosread`](https://github.com/RichardScottOZ/pyfosread) — Clean-room reader for PIMA SWIR `.fos` spectral files
- [`pywclread`](https://github.com/RichardScottOZ/pywclread) — Clean-room reader for ALT WellCAD binary `.wcl` borehole logs
- [`pyemread`](https://github.com/RichardScottOZ/pyemread) — Multi-dialect ASCII EM/IP/MT survey reader (`.tem`, `.pem`, `.sdm`, `.dmp`, `.gdd`, `.ip`, `.inv`)
- [`jcapriot/pygdb`](https://github.com/jcapriot/pygdb) ([fork](https://github.com/RichardScottOZ/pygdb)) — Clean-room Geosoft `.gdb`, `.geosoft_voxel`, `.geosoft_surface`, `.geosoft_3dv`, `.map`
- **GDAL** (`GSBG`, `GS7BG`, `GSAG`) — Standalone Golden Software Surfer `.grd` grid files
