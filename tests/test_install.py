"""Exercise the installer in an isolated home, including a path with spaces."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="wechat fixture ") as tmp:
    folder = Path(tmp)
    home = folder / "中文" / "codex demo"
    env = dict(os.environ, CODEX_HOME=str(home), USERPROFILE=str(folder))
    target = home / "skills" / "wechat-inbox"
    instructions = home / "AGENTS.md"

    def run(*args, fail=False):
        p = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(root / "install.py"), *args],
            env=env,
            cwd=folder,
            capture_output=True,
            timeout=20,
        )
        assert bool(p.returncode) == fail, (p.stdout, p.stderr)
        return p.stdout

    run("--status")
    assert not home.exists()
    run()
    assert (target / "scripts" / "receive.py").read_bytes() == (
        root / "skills" / "wechat-inbox" / "scripts" / "receive.py"
    ).read_bytes()
    assert not instructions.exists()
    assert b"Already" in run()
    original = b"\xef\xbb\xbf# My instructions\r\nKeep this line."
    instructions.write_bytes(original)
    run("--routing")
    first = instructions.read_bytes()
    assert first.startswith(original) and first.count(b"<!-- wechat-inbox:start -->") == 1
    run("--routing")
    assert instructions.read_bytes() == first
    user = target / "my-local-note.md"
    user.write_bytes(b"stay")
    run("--uninstall", fail=True)
    assert user.read_bytes() == b"stay"
    user.unlink()
    f = target / "SKILL.md"
    saved = f.read_bytes()
    f.write_bytes(b"customized")
    run(fail=True)
    run("--uninstall", fail=True)
    assert f.read_bytes() == b"customized"
    f.write_bytes(saved)
    instructions.write_bytes(first.replace(b"$wechat-inbox", b"modified"))
    run("--uninstall", fail=True)
    assert f.is_file()
    instructions.write_bytes(first)
    run("--uninstall")
    assert not target.exists() and instructions.read_bytes() == original
    run("--routing")
    instructions.write_bytes(instructions.read_bytes() + b"# Keep later edits")
    run("--uninstall")
    assert instructions.read_bytes().startswith(original) and instructions.read_bytes().endswith(
        b"# Keep later edits"
    )
    target.mkdir()
    (target / "SKILL.md").write_bytes(b"manual")
    run(fail=True)
    assert (target / "SKILL.md").read_bytes() == b"manual"
    print("PASS isolated install, repeat, opt-in routing, preservation and uninstall")
