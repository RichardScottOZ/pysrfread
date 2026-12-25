#!/usr/bin/env python3
"""Reproducible public government sample fetcher for pysrfread (gitignored under srf_samples/).

Uses HTTP Range requests to surgically extract only the target Golden Software
Surfer .srf files and their paired .grd/.dat witnesses from public government
mineral-exploration ZIP archives.
"""

from __future__ import annotations

import argparse
import io
import os
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path

HEADERS = {"User-Agent": "Mozilla/5.0 (pysrfread public-archive research)"}


class RemoteRangeFile(io.RawIOBase):
    """Seekable read-only file backed by HTTP Range requests."""

    def __init__(self, url: str, timeout: int = 30) -> None:
        self.url = url
        self.timeout = timeout
        self.pos = 0
        req = urllib.request.Request(url, method="HEAD", headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                self.size = int(resp.headers.get("Content-Length", "0"))
        except Exception:
            req2 = urllib.request.Request(url, headers={**HEADERS, "Range": "bytes=0-0"})
            with urllib.request.urlopen(req2, timeout=timeout) as resp:
                cr = resp.headers.get("Content-Range", "")
                self.size = int(cr.split("/")[-1]) if "/" in cr else int(resp.headers.get("Content-Length", "0"))
        if self.size <= 0:
            raise RuntimeError(f"Could not determine remote file size for {url}")
        self._buf_start = -1
        self._buf = b""

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.size + offset
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.size - self.pos
        if n <= 0 or self.pos >= self.size:
            return b""
        end = min(self.pos + n, self.size)
        if self._buf_start >= 0 and self._buf_start <= self.pos and end <= self._buf_start + len(self._buf):
            rel = self.pos - self._buf_start
            out = self._buf[rel : rel + (end - self.pos)]
            self.pos = end
            return out
        fetch_end = min(max(end, self.pos + 65536), self.size)
        req = urllib.request.Request(self.url, headers={**HEADERS, "Range": f"bytes={self.pos}-{fetch_end - 1}"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = resp.read()
        self._buf_start = self.pos
        self._buf = data
        take = end - self.pos
        self.pos = end
        return data[:take]

    def readinto(self, b: bytearray | memoryview) -> int:  # type: ignore[override]
        data = self.read(len(b))
        n = len(data)
        b[:n] = data
        return n


def extract_members(out_dir: Path, tag: str, url: str, pred: Callable[[str], bool]) -> None:
    print(f"\n=== [{tag}] ===")
    try:
        rf = RemoteRangeFile(url)
        with zipfile.ZipFile(rf, "r") as zf:
            for info in zf.infolist():
                if info.is_dir() or not pred(info.filename):
                    continue
                bn = os.path.basename(info.filename).replace(" ", "_")
                dest = out_dir / f"{tag}__{bn}"
                if dest.exists() and dest.stat().st_size == info.file_size:
                    print(f"  [CACHED] {dest.name} ({info.file_size:,} B)")
                    continue
                data = zf.read(info)
                dest.write_bytes(data)
                print(f"  [OK]     {dest.name} ({len(data):,} B)")
    except Exception as exc:
        print(f"  [WARN]   {type(exc).__name__}: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch public government Golden Software Surfer .srf samples.")
    parser.add_argument("--out", type=Path, default=Path("srf_samples"), help="Output directory (gitignored)")
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    extract_members(
        out_dir,
        "wa_gibb",
        "https://geodocsget.dmirs.wa.gov.au/api/GeoDocsGet?filekey=4aaf8893-f03a-48bc-bd00-e1f02d3b6b76-6j21wo9pci19zxkbxefihy76gwamo493oz5pjo3x",
        lambda n: n.lower().endswith((".srf", ".dat")),
    )
    extract_members(
        out_dir,
        "nt_29840",
        "https://geoscience.nt.gov.au/gemis/server/api/core/bitstreams/f6fe18b3-edbf-44b5-9cee-499fd747e228/content",
        lambda n: n.lower().endswith(".srf"),
    )
    extract_members(
        out_dir,
        "qc_gm69115",
        "https://gq.mines.gouv.qc.ca/documents/EXAMINE/GM69115/GM69115_1_CD1.ZIP",
        lambda n: n.lower()
        in {
            "3d inversion files/g2/3dfiles/nonrotated/l1only/tiprun2/plot2.srf",
            "3d inversion files/g2/3dfiles/nonrotated/l1only/tiprun2/xyz/100m.srf",
            "3d inversion files/g2/3dfiles/nonrotated/l1only/tiprun2/xyz/100m.grd",
            "3d inversion files/g2/3dfiles/nonrotated/l1only/tiprun2/xyz/180m.srf",
            "3d inversion files/g2/3dfiles/nonrotated/l1only/tiprun2/xyz/180m.grd",
            "3d inversion files/g2/3dfiles/nonrotated/l1only/stationloc.dat",
        },
    )
    extract_members(
        out_dir,
        "qc_gm72690",
        "https://gq.mines.gouv.qc.ca/documents/EXAMINE/GM72690/GM72690ADN001.zip",
        lambda n: os.path.basename(n).lower()
        in {
            "base map.srf",
            "gradient chargeability contour map.srf",
            "gradient contour maps.srf",
            "depth slice -100_ip.grd",
        },
    )
    extract_members(
        out_dir,
        "qc_gm71061",
        "https://gq.mines.gouv.qc.ca/documents/EXAMINE/GM71061/GM71061ADN001.zip",
        lambda n: os.path.basename(n).lower()
        in {"utm_n1_maps.srf", "n1_utm.dat", "n1_utm_mx_b.grd", "n1_utm_rho_b.grd"},
    )
    extract_members(
        out_dir,
        "vic_el4196_1999",
        "https://gsv.vic.gov.au/downloader/Downloader?ID=tenements/data_packages/Tenements_EL3747-EL4602.zip",
        lambda n: n.lower().endswith(".srf"),
    )
    extract_members(
        out_dir,
        "qc_gm70056",
        "https://gq.mines.gouv.qc.ca/documents/EXAMINE/GM70056/GM70056_1_CD1.ZIP",
        lambda n: os.path.basename(n).lower() in {"0e.srf", "1200e.srf"},
    )


if __name__ == "__main__":
    main()
