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

from package_release import BINARY_ARCHIVE, is_prerelease


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release_dir", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--mise", default="mise")
    parser.add_argument("--simulators", action="store_true")
    args = parser.parse_args()
    executable = os.path.abspath(args.mise) if os.path.dirname(args.mise) else args.mise
    archive = args.release_dir.resolve() / BINARY_ARCHIVE
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    repo = "lynns-lab/PrivateHeaderKit"
    # The release is not public yet. Serve its tag and asset locally so mise can
    # select the archive by name without querying GitHub for an unpublished tag.
    class CandidateHandler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            path = self.path.partition("?")[0]
            if path == f"/{archive.name}":
                return super().do_GET()
            if path == f"/repos/{repo}/releases/tags/{args.version}":
                data = json.dumps(release).encode()
            elif path == f"/repos/{repo}/releases":
                data = json.dumps([release]).encode()
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    handler = functools.partial(CandidateHandler, directory=str(archive.parent))
    with tempfile.TemporaryDirectory(prefix="privateheaderkit-mise-") as directory, \
            http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        root = Path(directory)
        environment = dict(os.environ, MISE_YES="1", **{
            f"MISE_{kind.upper()}_DIR": str(root / kind) for kind in ("config", "data", "cache", "state")
        })
        api = f"http://127.0.0.1:{server.server_port}"
        url = f"{api}/{archive.name}"
        release = {
            "tag_name": args.version, "draft": False, "prerelease": is_prerelease(args.version),
            "created_at": "2026-01-01T00:00:00Z",
            "assets": [{"name": archive.name, "browser_download_url": url,
                        "url": url, "digest": f"sha256:{digest}"}],
        }
        tool = f"github:{repo}"
        (root / "mise.toml").write_text(
            f'[tools."{tool}"]\n'
            f'version = {json.dumps(args.version.removeprefix("v"))}\n'
            f'asset_pattern = "{BINARY_ARCHIVE}"\n'
            'bin_path = "bin"\nstrip_components = 0\n'
            f'api_url = "{api}"\n'
        )

        def mise(*arguments, capture=False):
            return subprocess.run([executable, *arguments], cwd=root, env=environment,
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
