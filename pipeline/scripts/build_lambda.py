import argparse
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
ROOT = PIPELINE.parent
PLATFORM = "aarch64-manylinux_2_28"
PYTHON_VERSION = "3.15"
FIXED_DATE = (1980, 1, 1, 0, 0, 0)
EXCLUDED_DIRS = frozenset({"__pycache__", "bin"})
EXCLUDED_SUFFIXES = (".pyc", ".pyo")


def uv(*args: str) -> None:
    executable = os.environ.get("UV") or shutil.which("uv")
    if executable is None:
        raise SystemExit("no se encontró uv en el PATH")
    subprocess.run([executable, *args], check=True, cwd=PIPELINE)


def install_dependencies(target: Path, workdir: Path) -> None:
    requirements = workdir / "requirements.txt"
    uv(
        "export",
        "--frozen",
        "--no-dev",
        "--no-emit-project",
        "--quiet",
        "--output-file",
        str(requirements),
    )
    uv(
        "pip",
        "install",
        "--requirement",
        str(requirements),
        "--target",
        str(target),
        "--python-platform",
        PLATFORM,
        "--python-version",
        PYTHON_VERSION,
        "--only-binary",
        ":all:",
        "--no-deps",
        "--require-hashes",
        "--quiet",
    )


def copy_sources(target: Path) -> None:
    shutil.copytree(
        PIPELINE / "src" / "noticias",
        target / "noticias",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    (target / "config").mkdir()
    shutil.copy2(ROOT / "config" / "sources.yaml", target / "config" / "sources.yaml")


def included(path: Path, base: Path) -> bool:
    parts = path.relative_to(base).parts
    return not EXCLUDED_DIRS.intersection(parts) and not path.name.endswith(EXCLUDED_SUFFIXES)


def write_zip(source: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(
        (path for path in source.rglob("*") if path.is_file() and included(path, source)),
        key=lambda path: path.relative_to(source).as_posix(),
    )
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(source).as_posix(), FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="Empaqueta el código de las Lambdas.")
    parser.add_argument("--output", type=Path, default=PIPELINE / "dist" / "lambda.zip")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        workdir = Path(temporary)
        package = workdir / "package"
        install_dependencies(package, workdir)
        copy_sources(package)
        write_zip(package, args.output.resolve())
    size = args.output.stat().st_size / 1024 / 1024
    print(f"{args.output} ({size:.1f} MiB)")


if __name__ == "__main__":
    main()
