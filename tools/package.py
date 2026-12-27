"""Build both distributions from a fixed allowlist, then smoke-test both ZIPs."""

import os
import re
import subprocess
import sys
import tempfile
import zipfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
CORE = (
    "install.cmd",
    "install.py",
    "LICENSE",
    "VERSION",
    "START.md",
    "skills/wechat-inbox/SKILL.md",
    "skills/wechat-inbox/agents/openai.yaml",
    "skills/wechat-inbox/scripts/receive.py",
)
EXTRA = {"WeChatQuiet.exe": "build/WeChatQuiet.exe", "tray-status.ps1": "tools/tray-status.ps1"}


def build(name, extra):
    target = DIST / name
    files = {item: item for item in CORE} | extra
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for dest, source in files.items():
            path = ROOT / source
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or not path.is_file():
                raise ValueError(source)
            data = path.read_bytes()
            if dest.endswith(".cmd"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if dest.endswith(".exe") and not data.startswith(b"MZ"):
                raise ValueError("Expected an x64 Windows executable")
            info = zipfile.ZipInfo(dest, (2026, 1, 1, 0, 0, 0))
            info.create_system = 0
            info.external_attr = 32
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(target) as z, tempfile.TemporaryDirectory() as scratch:
        if z.testzip() is not None or list(files) != z.namelist():
            raise ValueError("ZIP validation failed")
        d = Path(scratch)
        # Only the exact locally supplied entries above are extracted.
        z.extractall(d / "unpacked")
        env = dict(os.environ, USERPROFILE=scratch, CODEX_HOME=str(d / "demo home"))
        for action in (["--routing"], ["--uninstall"]):
            subprocess.run(
                [sys.executable, "-I", "-X", "utf8", "install.py", *action],
                cwd=d / "unpacked",
                env=env,
                check=True,
                timeout=20,
                stdout=subprocess.DEVNULL,
            )
            installed = d / "demo home" / "skills" / "wechat-inbox" / "SKILL.md"
            if installed.exists() != (action == ["--routing"]):
                raise ValueError("Incorrect installation state")
    print("Verified", name, len(files), "files")
    return sha256(target.read_bytes()).hexdigest() + "  " + name + "\n"


if __name__ == "__main__":
    version = (ROOT / "VERSION").read_text("utf8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit("Invalid release version")
    DIST.mkdir(exist_ok=True)
    sums = build("wechat-inbox-skill.zip", {}) + build("wechat-inbox-windows-x64.zip", EXTRA)
    (DIST / "SHA256SUMS").write_text(sums, encoding="ascii", newline="\n")
    print("WeChat Inbox", version)
    print(sums, end="")
