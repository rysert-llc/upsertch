#!/usr/bin/env python3
"""Download and run the 72-hour UpsertCH™ Linux trial binary.

Usage:
  # Install a persistent 72-hour local trial in ~/upsertch-trial and run smoke tests:
  python3 try-upsertch.py --accept-terms

  # Run a zero-footprint smoke test in a temporary directory and clean up automatically:
  python3 try-upsertch.py --ephemeral --accept-terms

Review the evaluation terms in LICENSE or https://rysert.com/terms/#agent before running.
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

TRIAL_ENDPOINT = "https://rysert.com/api/agent/trial"
USER_AGENT = "Rysert-Trial/1.0"
SUPPORTED_OS = ("ubuntu", "debian", "rocky")
ARCH_MAP = {"x86_64": "x86_64", "aarch64": "arm64"}

SMOKE_SQL = """\
CREATE TABLE demo (id UInt64, v String) ENGINE=UpsertCH UNIQUE KEY id;
INSERT INTO demo VALUES (1, 'initial');
INSERT INTO demo VALUES (1, 'hello');
SELECT v FROM demo WHERE id = 1;
CREATE TABLE cache_test (id UInt64, v UInt64) ENGINE=MemCache(v) KEYS (id);
INSERT INTO cache_test VALUES (1, 10);
INSERT INTO cache_test VALUES (1, 42);
SELECT v FROM cache_test WHERE id = 1;
"""

LAUNCHER_SCRIPT = """\
#!/usr/bin/env bash
set -eu
umask 077
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
export UPSERTCH_LICENSE="$SCRIPT_DIR/developer.lic"
limit=$(awk -F: 'NR==1 { print ($5=="16" ? 16 : 8); exit }' "$UPSERTCH_LICENSE")
cpus=$(python3 -c 'import os, sys; limit=int(sys.argv[1]); print(",".join(map(str, sorted(os.sched_getaffinity(0))[:limit])))' "$limit")
exec taskset -c "$cpus" "$SCRIPT_DIR/upsertch" local "$@"
"""


def detect_platform(os_override: str | None) -> tuple[str, str]:
    arch = ARCH_MAP.get(platform.machine())
    if not arch:
        sys.exit(f"Unsupported architecture: {platform.machine()} (expected x86_64 or aarch64)")

    if os_override:
        distro = os_override.lower()
    else:
        try:
            distro = platform.freedesktop_os_release().get("ID", "").lower()
        except OSError:
            distro = ""

    if distro not in SUPPORTED_OS:
        sys.exit(
            f"Unsupported Linux distro '{distro or 'unknown'}'. "
            f"Supported: {', '.join(SUPPORTED_OS)} (or pass --os ubuntu|debian|rocky)."
        )
    return distro, arch


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest()


def request_trial(distro: str, arch: str) -> dict:
    payload = json.dumps({"os": distro, "arch": arch, "accept_terms": True}).encode()
    headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    req = Request(TRIAL_ENDPOINT, data=payload, headers=headers)
    with urlopen(req, timeout=30) as resp:
        return json.load(resp)


def download_and_extract(trial: dict, dest: Path) -> Path:
    url = trial.get("download_url", "")
    expected_sha = trial.get("sha256", "")
    if not url.startswith(TRIAL_ENDPOINT + "?token="):
        sys.exit("Unexpected download URL returned by trial API.")

    dest.mkdir(parents=True, exist_ok=True)
    os.chmod(dest, 0o700)

    lic_path = dest / "developer.lic"
    lic_path.write_text(trial["license"], encoding="utf-8")
    os.chmod(lic_path, 0o600)

    archive_path = dest / "upsertch-trial.tar.gz"
    req = Request(url, headers={"User-Agent": USER_AGENT})
    print("Downloading UpsertCH™ 72-hour trial archive...")
    with urlopen(req, timeout=180) as src, archive_path.open("wb") as dst:
        shutil.copyfileobj(src, dst)

    actual_sha = sha256_file(archive_path)
    if actual_sha != expected_sha:
        archive_path.unlink(missing_ok=True)
        sys.exit("Archive SHA-256 checksum mismatch. Aborting.")
    print(f"Verified archive SHA-256: {actual_sha[:16]}...")

    subprocess.run(
        ["tar", "-xzf", str(archive_path), "--strip-components=1", "--no-same-owner"],
        cwd=dest,
        check=True,
    )
    archive_path.unlink(missing_ok=True)

    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=dest, check=True)
    os.chmod(dest / "upsertch", 0o700)
    return lic_path


def run_smoke_test(dest: Path, lic_path: Path) -> None:
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))[:8]))
    env = dict(os.environ, UPSERTCH_LICENSE=str(lic_path), HOME=str(dest))
    result = subprocess.run(
        ["taskset", "-c", cpus, "./upsertch", "local", "--multiquery", "-q", SMOKE_SQL],
        cwd=dest,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    lines = [
        line for line in result.stdout.splitlines()
        if not line.startswith("CreateIOUring failed:")
    ]
    if lines != ["hello", "42"]:
        sys.exit(f"Unexpected smoke test output: {lines!r}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download and verify the 72-hour UpsertCH™ Linux trial binary."
    )
    parser.add_argument(
        "--accept-terms",
        action="store_true",
        help="Required. Confirm acceptance of the UpsertCH™ Developer Evaluation Terms.",
    )
    parser.add_argument(
        "--ephemeral",
        action="store_true",
        help="Run smoke tests in a temporary directory and delete all files on exit.",
    )
    parser.add_argument(
        "--dir",
        default=str(Path.home() / "upsertch-trial"),
        help="Installation directory for persistent local trial (default: ~/upsertch-trial).",
    )
    parser.add_argument(
        "--os",
        choices=SUPPORTED_OS,
        default=None,
        help="Override detected Linux distro (ubuntu, debian, or rocky).",
    )
    args = parser.parse_args()

    if not args.accept_terms:
        sys.exit(
            "You must pass --accept-terms to confirm acceptance of the evaluation terms "
            "(see LICENSE or https://rysert.com/terms/#agent)."
        )
    if os.getuid() == 0:
        sys.exit("Please run as a regular (non-root) user.")

    os.umask(0o077)
    distro, arch = detect_platform(args.os)
    print(f"Detected platform: Linux {distro} ({arch})")
    print("Requesting 72-hour offline trial license from rysert.com...")
    trial = request_trial(distro, arch)
    expires_at = trial.get("expires_at", "unknown")

    if args.ephemeral:
        with tempfile.TemporaryDirectory(prefix="upsertch-") as tmp:
            root = Path(tmp)
            lic_path = download_and_extract(trial, root)
            run_smoke_test(root, lic_path)
        print(f"PASS | UpsertCH: hello | MemCache: 42 | Expires: {expires_at}")
        print("Ephemeral trial directory cleaned up.")
        return

    dest = Path(args.dir).expanduser().resolve()
    if dest.exists() and any(dest.iterdir()):
        sys.exit(
            f"Target directory already exists and is not empty: {dest}\n"
            "Remove it or choose a fresh path with --dir <path>."
        )

    lic_path = download_and_extract(trial, dest)
    launcher = dest / "run-local"
    launcher.write_text(LAUNCHER_SCRIPT, encoding="utf-8")
    os.chmod(launcher, stat.S_IRWXU)

    run_smoke_test(dest, lic_path)
    print(f"PASS | UpsertCH: hello | MemCache: 42 | Expires: {expires_at}")
    print()
    print(f"Installed to: {dest}")
    print("Start an interactive SQL session:")
    print(f"  {launcher} --path {dest}/data")
    print()
    print("Need 90 days & 16 CPUs? Free Developer Edition: https://rysert.com/download/")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as err:
        sys.exit(f"Trial API returned HTTP {err.code}. See https://rysert.com/agents/ for quota details.")
    except KeyboardInterrupt:
        sys.exit(130)
