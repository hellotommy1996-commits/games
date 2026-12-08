#!/usr/bin/env python3
"""Expand Unity gzip assets into an ordinary GitHub Pages static site."""

import argparse
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
COPY_FILES = ("index.html", "mobile.css", "mobile.js", "Build/UnityLoader.js")
ASSETS = {
    "dataUrl": ("WebGL.data.unityweb", "WebGL.data"),
    "wasmCodeUrl": ("WebGL.wasm.code.unityweb", "WebGL.wasm"),
    "wasmFrameworkUrl": ("WebGL.wasm.framework.unityweb", "WebGL.framework.js"),
}
HEADERS = {
    "WebGL.data": b"UnityWebData1.0\0",
    "WebGL.wasm": b"\0asm\1\0\0\0",
}


def prepare(source, output):
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Source and output must not overlap")
    if output.exists() and not (
        output.is_dir()
        and (output / ".nojekyll").is_file()
        and (output / "Build/WebGL.json").is_file()
    ):
        raise ValueError("Refusing to replace an unmanaged output directory")
    config = json.loads((source / "Build/WebGL.json").read_text(encoding="utf-8"))
    for key, (compressed, _) in ASSETS.items():
        if config.get(key) != compressed:
            raise ValueError(f"Unexpected {key}: expected {compressed!r}")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Validate a complete candidate before replacing an earlier good build.
    with tempfile.TemporaryDirectory(prefix=".pages-build-", dir=output.parent) as folder:
        temporary = Path(folder)
        candidate = temporary / "site"
        (candidate / "Build").mkdir(parents=True)
        for relative in COPY_FILES:
            shutil.copyfile(source / relative, candidate / relative)
        for key, (compressed, expanded) in ASSETS.items():
            target = candidate / "Build" / expanded
            with gzip.open(source / "Build" / compressed, "rb") as incoming:
                with target.open("wb") as outgoing:
                    # Reading through EOF verifies the gzip trailer and CRC.
                    shutil.copyfileobj(incoming, outgoing)
            if expanded in HEADERS:
                with target.open("rb") as stream:
                    header = HEADERS[expanded]
                    if stream.read(len(header)) != header:
                        raise ValueError(f"Invalid header: {expanded}")
            # UnityLoader resolves these names relative to Build/WebGL.json.
            config[key] = expanded
        (candidate / "Build/WebGL.json").write_text(
            json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (candidate / ".nojekyll").touch()
        previous = temporary / "previous"
        if output.exists():
            output.rename(previous)
        try:
            candidate.rename(output)
        except OSError:
            if previous.exists():
                previous.rename(output)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "site")
    parser.add_argument("--output", type=Path, default=ROOT / "_public")
    args = parser.parse_args()
    try:
        prepare(args.source.resolve(), args.output.resolve())
    except (OSError, EOFError, ValueError) as error:
        print(f"Pages build failed: {error}", file=sys.stderr)
        return 1
    print("Prepared GitHub Pages static site.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
