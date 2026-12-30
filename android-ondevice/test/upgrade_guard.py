"""Offline gate for a *pair* of APKs. Never opens adb or modifies the device."""
import argparse
from dataclasses import dataclass
import pathlib
import re
import subprocess
import sys

MAIN = 'id.rusaai.ondevice'
TRIAL = MAIN + '.trial3601'


@dataclass(frozen=True)
class Apk:
    package: str
    code: int
    signer: str
    debug: bool


def inspect(tools, path):
    def run(name, *args):
        return subprocess.run([str(tools / name), *args, str(path.resolve())],
                              timeout=150, check=True, capture_output=True, text=True).stdout
    cert = run("apksigner", "verify", "--verbose", "--print-certs")
    pins = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})$", cert, re.M)
    if len(pins) != 1 or "Number of signers: 1\n" not in cert:
        raise ValueError("single verified signer required")
    info = run("aapt", "dump", "badging")
    match = re.search(r"^package: name='([^']+)' versionCode='([0-9]+)'", info, re.M)
    if not match or int(match[2]) < 1:
        raise ValueError("unknown APK identity")
    return Apk(match[1], int(match[2]), pins[0].lower(),
               "application-debuggable" in info or "android debug" in cert.lower())


def gate(old, new, pin, trial=False):
    target = TRIAL if trial else MAIN
    if old.package != target or new.package != target:
        return "WRONG_PACKAGE"
    if not re.fullmatch("[a-fA-F0-9]{64}", pin) or old.signer != pin.lower():
        return "UNTRUSTED_BASE"
    if new.signer != old.signer:
        return "SIGNER_MISMATCH"
    if new.code <= old.code:
        return "VERSION_NOT_HIGHER"
    if old.debug != trial or new.debug != trial:
        return "WRONG_CHANNEL"
    return "TRIAL_ONLY" if trial else "COMPATIBLE_PAIR"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("old", type=pathlib.Path)
    p.add_argument("new", type=pathlib.Path)
    p.add_argument("--build-tools", required=True, type=pathlib.Path)
    p.add_argument("--pinned-cert", required=True, help="Independently retained SHA-256 of owner certificate")
    p.add_argument("--trial", action="store_true", help="Never permits production package")
    a = p.parse_args()
    try:
        result = gate(inspect(a.build_tools, a.old), inspect(a.build_tools, a.new),
                      a.pinned_cert, a.trial)
    except (ValueError, OSError, subprocess.SubprocessError):
        result = "UNVERIFIED"
    print(result)
    if result not in ("TRIAL_ONLY", "COMPATIBLE_PAIR"):
        print("BLOCKED: jangan hapus instalasi lama atau timpa data.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
