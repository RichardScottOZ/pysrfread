"""Command-line interface for pysrfread (``pysrfread info`` / ``pysrfread convert``)."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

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
from .reader import read_srf


def _safe_stem(src_path: str, fallback: str) -> str:
    if not src_path:
        return fallback
    # Handle Windows backslashes cleanly on all OSes
    base = src_path.replace("\\", "/").rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0] if "." in base else base
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("_")
    return clean or fallback


def _cmd_info(files: list[Path]) -> int:
    for fp in files:
        doc = read_srf(fp)
        h = doc.header
        print(
            f"{fp.name}: gen={h.generation} fmt={h.format_version} app={h.app_version!r} "
            f"grids={len(doc.grids)} post_tables={len(doc.post_tables)}"
        )
        for g in doc.grids:
            print(
                f"  [grid #{g.index}] {g.ncols}x{g.nrows} ({g.dtype}) "
                f"x=[{g.x_min:.3f}, {g.x_max:.3f}] y=[{g.y_min:.3f}, {g.y_max:.3f}] "
                f"z=[{g.z_min:.4g}, {g.z_max:.4g}] valid={g.n_valid:,}/{g.n_cells:,} src={g.source_path!r}"
            )
        for t in doc.post_tables:
            print(
                f"  [post #{t.index}] {t.n_rows}x{t.n_cols} "
                f"x_col={t.x_col} y_col={t.y_col} label_col={t.label_col} src={t.source_path!r}"
            )
    return 0


def _cmd_convert(src: Path, out_dir: Path, grid_fmt: str, post_fmt: str) -> int:
    doc = read_srf(src)
    out_dir.mkdir(parents=True, exist_ok=True)
    gfmt = grid_fmt.lower().lstrip(".")
    pfmt = post_fmt.lower().lstrip(".")

    for g in doc.grids:
        stem = _safe_stem(g.source_path, f"grid_{g.index}")
        dst = out_dir / f"{src.stem}__grid{g.index}_{stem}.{gfmt}"
        if gfmt == "asc":
            export_grid_asc(g, dst)
        elif gfmt == "csv":
            export_grid_csv(g, dst)
        elif gfmt == "parquet":
            export_grid_parquet(g, dst)
        elif gfmt == "vti":
            export_grid_vti(g, dst)
        elif gfmt == "geoh5":
            export_grid_geoh5(g, dst)
        else:
            raise ValueError(f"Unsupported grid format: {gfmt}")
        print(f"Wrote {dst} ({g.ncols}x{g.nrows}, {g.n_valid:,} valid cells)")

    for t in doc.post_tables:
        stem = _safe_stem(t.source_path, f"post_{t.index}")
        dst = out_dir / f"{src.stem}__post{t.index}_{stem}.{pfmt}"
        if pfmt == "csv":
            export_post_csv(t, dst)
        elif pfmt == "parquet":
            export_post_parquet(t, dst)
        elif pfmt == "geojson":
            export_post_geojson(t, dst)
        else:
            raise ValueError(f"Unsupported post-table format: {pfmt}")
        print(f"Wrote {dst} ({t.n_rows} rows x {t.n_cols} cols)")

    if not doc.grids and not doc.post_tables:
        print(f"No embedded grids or post tables found in {src.name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pysrfread",
        description="Clean-room reader & open-format exporter for Golden Software Surfer (.srf) files.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_info = sub.add_parser("info", help="Summarize embedded grids and post tables in .srf file(s).")
    p_info.add_argument("files", nargs="+", type=Path, help=".srf file(s) to inspect")

    p_conv = sub.add_parser("convert", help="Extract all embedded grids & post tables from a .srf file.")
    p_conv.add_argument("input", type=Path, help="Input .srf file")
    p_conv.add_argument("-o", "--output", type=Path, required=True, help="Output directory")
    p_conv.add_argument("--grid-format", default="asc", choices=["asc", "csv", "parquet", "vti", "geoh5"])
    p_conv.add_argument("--post-format", default="csv", choices=["csv", "parquet", "geojson"])

    args = parser.parse_args(argv)
    if args.cmd == "info":
        return _cmd_info(args.files)
    if args.cmd == "convert":
        return _cmd_convert(args.input, args.output, args.grid_format, args.post_format)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
