#!/usr/bin/env python3
"""Install the release candidate with mise and exercise the installed CLI and helpers."""

import argparse
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from package_release import BINARY_ARCHIVE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release_dir", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--mise", default="mise")
    parser.add_argument("--simulators", action="store_true")
    args = parser.parse_args()
    archive = args.release_dir.resolve() / BINARY_ARCHIVE
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(archive.parent))
    with tempfile.TemporaryDirectory(prefix="privateheaderkit-mise-") as directory, \
            http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        root = Path(directory)
        environment = dict(os.environ, MISE_YES="1", **{
            f"MISE_{kind.upper()}_DIR": str(root / kind) for kind in ("config", "data", "cache", "state")
        })
        # The candidate is still private, so serve it to the GitHub backend over loopback.
        url = f"http://127.0.0.1:{server.server_port}/{archive.name}"
        tool = "github:lynns-lab/PrivateHeaderKit"
        (root / "mise.toml").write_text(
            f'[tools."{tool}"]\n'
            f'version = {json.dumps(args.version.removeprefix("v"))}\n'
            f'asset_pattern = "{BINARY_ARCHIVE}"\n'
            'bin_path = "bin"\nstrip_components = 0\n'
            f'checksum = "sha256:{digest}"\n'
            f'platforms.macos-arm64.url = {json.dumps(url)}\n'
        )

        def mise(*arguments, capture=False):
            return subprocess.run([args.mise, *arguments], cwd=root, env=environment,
                                  check=True, text=True, stdout=subprocess.PIPE if capture else None)

        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            mise("trust")
            mise("lock", "--platform", "macos-arm64", tool)
            mise("install", "--locked", tool)
        finally:
            server.shutdown()
            thread.join()
        prefix = Path(mise("where", tool, capture=True).stdout.strip())
        command = Path(mise("which", "privateheaderkit", capture=True).stdout.strip())
        if not command.samefile(prefix / "libexec/privateheaderkit"):
            raise ValueError(f"mise selected an unexpected command: {command}")
        version = mise("exec", "--", "privateheaderkit", "--tool-version", capture=True).stdout.strip()
        if version != args.version:
            raise ValueError(f"mise installed {version!r}, expected {args.version!r}.")
        cohort = prefix / "libexec"
        for name in ("privateheaderkit-raw-helper", "privateheaderkit-sim-helper",
                     "privateheaderkit-watch-sim-helper", "privateheaderkit-device-helper"):
            if not os.access(cohort / name, os.X_OK):
                raise ValueError(f"Missing or non-executable helper: {name}")
        smoke = Path(__file__).with_name("smoke_release_binaries.py")
        subprocess.run([sys.executable, smoke, "--cohort-dir", cohort,
                        *([] if args.simulators else ["--platform", "macOS"])], check=True)


if __name__ == "__main__":
    main()
