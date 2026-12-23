"""Build the Lambda zip: the pinned Linux wheels, the four packages it needs, and the start script.

    python infra/console/package.py            # build/api.zip from requirements.txt
    python infra/console/package.py --lock     # write requirements.txt again from requirements.in

No Docker: every dependency has a ready wheel for Linux on arm64, and pip refuses anything else.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, BUILD = HERE.parents[1], HERE / "build"
CODE = ["bench_service", "research_bench", "quant_engine", "llm_gateway"]
LEFT_OUT = {"tests", "ledger_ft", "__pycache__"}
FOR_LAMBDA = ["--platform", "manylinux2014_aarch64", "--platform", "manylinux_2_28_aarch64",
              "--python-version", "3.13", "--implementation", "cp", "--only-binary=:all:"]
SAME_DATE = (2026, 1, 1, 0, 0, 0)       # the same files always give the same zip
EXECUTABLE, READABLE = 0o755 << 16, 0o644 << 16


def install(requirements: Path, target: Path, *extra: str) -> None:
    shutil.rmtree(target, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--target",
                    str(target), *FOR_LAMBDA, *extra, "-r", str(requirements)], check=True)


def lock() -> None:
    """Pin every package, also the ones the direct ones bring in."""
    install(HERE / "requirements.in", BUILD / "lock")
    pins = sorted("{}=={}".format(*folder.name.removesuffix(".dist-info").rsplit("-", 1))
                  for folder in (BUILD / "lock").glob("*.dist-info"))
    (HERE / "requirements.txt").write_text("\n".join(pins) + "\n", encoding="utf-8", newline="\n")
    print(f"pinned {len(pins)} packages")


def files() -> list[tuple[str, Path]]:
    """Every file of the zip: its name there, and where it is now."""
    packages = BUILD / "packages"
    found = [(path.relative_to(packages).as_posix(), path) for path in packages.rglob("*") if path.is_file()]
    for name in CODE:
        found += [(path.relative_to(ROOT).as_posix(), path) for path in (ROOT / name).rglob("*.py")]
    return sorted((name, path) for name, path in found if not LEFT_OUT & set(name.split("/")[:-1]))


def build() -> None:
    install(HERE / "requirements.txt", BUILD / "packages", "--no-deps")
    target = BUILD / "api.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        script = zipfile.ZipInfo("run.sh", SAME_DATE)
        script.external_attr = EXECUTABLE
        archive.writestr(script, (HERE / "run.sh").read_bytes().replace(b"\r\n", b"\n"))
        for name, path in files():
            entry = zipfile.ZipInfo(name, SAME_DATE)
            entry.external_attr, entry.compress_type = READABLE, zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())
    print(f"{target.relative_to(ROOT)}: {target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    lock() if "--lock" in sys.argv else build()
