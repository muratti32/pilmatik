"""Komut satırı: `uv run python -m pilmatik_cad [--out KLASÖR]`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pilmatik_cad.export import DEFAULT_OUTPUT_DIR, export_all
from pilmatik_cad.params import DEFAULT
from pilmatik_cad.references import display_model


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m pilmatik_cad",
        description="Pilmatik baskı parçalarını STL + STEP, montajları STEP olarak üretir.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"çıktı klasörü (varsayılan: {DEFAULT_OUTPUT_DIR})",
    )
    args = parser.parse_args(argv)
    output_dir: Path = args.out
    try:
        result = export_all(DEFAULT, output_dir)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"hata: {error}", file=sys.stderr)
        return 1
    for path in result.files:
        print(f"{path}  ({path.stat().st_size / 1024:.0f} KB)")
    print(f"ekran modeli: {display_model(DEFAULT.display).source.value}")
    print(f"{len(result.files)} dosya yazıldı: {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
