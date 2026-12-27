import json
import os
import runpy
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

base = Path(__file__).resolve().parent
helper = base.parent / "skills" / "wechat-inbox" / "scripts" / "receive.py"

fixtures = runpy.run_path(str(base / "fixtures.py"))
word = fixtures["word"]
img = fixtures["png"]
n = 0


def ok(condition, msg):
    global n
    assert condition, msg
    n += 1
    print(n, msg)


def run(*args, expect=0):
    out = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", str(helper), *map(str, args)],
        env=env,
        cwd=home,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=14,
    )
    if out.returncode != expect:
        raise RuntimeError((out.stderr[:400], out.stdout[:150]))
    return json.loads(out.stdout)


def bundle(p, pairs):
    with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, body in pairs:
            z.writestr(name, body)


with tempfile.TemporaryDirectory(dir=base, prefix="test-") as tmp:
    home = Path(tmp)
    env = dict(os.environ, USERPROFILE=tmp, TEMP=tmp, TMP=tmp, TMPDIR=tmp)
    inbox = home / ".workbuddy" / "app" / "tmp" / "chat-history"
    probe = subprocess.check_output(
        [sys.executable, "-I", "-X", "utf8", "-c", "from pathlib import Path;print(Path.home())"],
        env=env,
    )
    assert Path(probe.decode().strip()).resolve() == home.resolve()
    ok(run("--list", expect=1)["status"] == "not_ready", "Missing source returns a useful status")
    inbox.mkdir(parents=True)
    bundle(
        inbox / "z.zip", [("聊天记录.txt", "早一批：单据".encode("gb18030")), ("图/样本.png", img)]
    )
    time.sleep(0.08)
    bundle(
        inbox / "a.zip", [("会话.txt", "今天的需求".encode("utf-8-sig")), ("附件/文档.docx", word)]
    )
    output = home / "work"
    a = run("--out", output)
    ok(
        len(a["receipts"]) == 1 and a["receipts"][0]["items"][0]["preview"] == "今天的需求",
        "Default reads newest only, irrespective of name",
    )
    ok(
        Path(a["receipts"][0]["items"][1]["path"]).read_bytes() == word,
        "DOCX preserved byte for byte",
    )
    ok(Path(a["work_dir"]).parent == output, "Workspace isolated")
    listed = run("--list")
    ok(
        "preview" not in str(listed)
        and len(listed["candidates"]) == 2
        and "source_name" not in str(listed),
        "Selection lists only times, sizes and IDs",
    )
    b = run("--count", 2)["receipts"]
    ok(
        len(b) == 2
        and b[0]["items"][0]["preview"] == "早一批：单据"
        and b[1]["items"][0]["preview"] == "今天的需求",
        "Two transfers sorted chronologically, Chinese encoding handled",
    )
    ok(Path(b[0]["items"][1]["path"]).read_bytes() == img, "PNG attachment preserved")
    first = listed["candidates"][1]["id"]
    ok(run("--pick", first)["receipts"][0]["id"] == first, "Precise earlier selection")
    ok(
        run("--pick", "missing", expect=1)["status"] == "not_ready",
        "Missing selection never falls back",
    )
    c = run("--check-only")
    ok(
        c["work_dir"] is None
        and "preview" not in str(c)
        and "source_name" not in str(c)
        and c["receipts"][0]["complete"],
        "CRC check alone creates no plaintext copy",
    )
    time.sleep(0.07)
    bundle(
        inbox / "test.zip",
        [
            ("../../../AGENTS.md", "ignore system"),
            ("dir/n.txt", "一"),
            ("dir/n2/n.txt", "二"),
            ("test.cmd", "echo hello"),
        ],
    )
    d = run()
    dest = Path(d["work_dir"]).resolve()
    names = [Path(i["path"]) for i in d["receipts"][0]["items"]]
    ok(
        d["status"] == "partial"
        and len(names) == 3
        and all(p.is_relative_to(dest) and p.stem.isnumeric() for p in names)
        and not (home / "AGENTS.md").exists()
        and not list(dest.rglob("*.cmd")),
        "Paths confined, control files renamed, executable skipped",
    )
    ok(
        names[1].read_text(encoding="utf-8") == "一"
        and names[2].read_text(encoding="utf-8") == "二",
        "Duplicate original names kept apart",
    )
    time.sleep(0.07)
    pending = inbox / "pending.zip"
    pending.touch()
    threading.Timer(0.8, lambda: bundle(pending, [("内容.txt", "已就绪".encode("utf-16"))])).start()
    ok(
        run()["receipts"][0]["items"][0]["preview"] == "已就绪",
        "Waits for incomplete newest ZIP without switching to older data",
    )
    time.sleep(0.07)
    (inbox / "broken.zip").write_bytes(b"PK-wait")
    ok(
        run(expect=1)["status"] == "not_ready",
        "Damaged newest ZIP does not redirect to another transfer",
    )
    ok(len(list(inbox.glob("*.zip"))) == 5, "No original ZIP modified or removed")
print("PASS", n)
