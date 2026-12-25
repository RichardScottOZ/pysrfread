# Public Sample Corpus Provenance

Every validation check and figure in `pysrfread` is derived strictly from publicly archived statutory government mineral-exploration filings. No proprietary or private files are committed to this repository; `fetch_srf_samples.py` reproduces the local `srf_samples/` corpus directly from official government portals.

| Tag | Jurisdiction & Portal | Report / Package | `.srf` Files Verified | Paired Open-Format Witnesses |
| :--- | :--- | :--- | :--- | :--- |
| `qc_gm71061` | Québec — MERN EXAMINE | GM71061 (`GM71061ADN001.zip`) | `UTM_n1_maps.srf` (Surfer 9.11 `fmt=403`: 2 grids + 5 post tables) | `n1_UTM_Mx_b.grd` & `n1_UTM_Rho_b.grd` (**459,800/459,800** exact bit-for-bit `float64` match), `n1_UTM.dat` (**642×6** rows, 0 mismatches, `0.0` err) |
| `qc_gm69115` | Québec — MERN EXAMINE | GM69115 (`GM69115_1_CD1.ZIP`) | `100m.srf`, `180m.srf`, `Plot2.srf` (Surfer 8.6 `fmt=300`) | `100m.grd` & `180m.grd` (**20,000/20,000** exact bit-for-bit `float64` match) + `G2l1only.txt` embedded post tables |
| `qc_gm72690` | Québec — MERN EXAMINE | GM72690 (`GM72690ADN001.zip`) | `Base_map.srf`, `Gradient_Chargeability_Contour_map.srf`, `Gradient_Contour_maps.srf` (Surfer 8.0 `fmt=300`) | Recovers 5 embedded IP/resistivity grids + 9 embedded Excel worksheets (DDH collars, coordinates, Au occurrences) |
| `qc_gm70056` | Québec — MERN EXAMINE | GM70056 (`GM70056_1_CD1.ZIP`) | `0E.srf`, `1200E.srf` (Surfer 9.11 `fmt=403`) | `.srf`-only archive: recovers 4 embedded IP/resistivity grids (`800×55`, `1320×55`) + 6 embedded 78-col pseudosection worksheets |
| `nt_29840` | Northern Territory — GEMIS | EL29840 Ground Mag (2015) | `ppr010.srf` (Surfer 9.8 `fmt=403` `CSurfaceNode`) | `.srf`-only grid: recovers `52×100` ground-magnetics `ppr010aUTM25_6_10.grd` |
| `wa_gibb` | Western Australia — DMIRS WAMEX | Gibb Rock E70/2793 Ground Mag (2008) | `Gibb_Rock_...Traverses.srf`, `LINE_1.SRF`, `LINE_2.SRF` (Surfer 8.6 `fmt=300`) | `Gibb_Rock_...stations.dat` (**185/185** points `0.000000000000` err), `line_1.dat` (**86** pts), `line_2.dat` (**99** pts) |
| `vic_el4196_1999` | Victoria — GSV | Tenements EL3747–EL4602 (`EL4196_28477`, 1999) | `EL4196_G28477_199909_bk_to_h_to_amg.srf` (Surfer 6 `1991–1994`) | Recovers `111×67` `float32` aeromagnetic grid (`BK-H-AMG.GRD`, 7,437 valid cells) |
