import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github" / "scripts" / "truth.py"


def run(args, cwd):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, text=True, capture_output=True)


def test_self_test_fails_closed_cases():
    result = run(["--self-test", "validate"], ROOT)
    # validate of the real tree may fail before generate; self-test must still print ok first
    assert "self-test ok" in result.stdout, result.stdout + result.stderr


def test_projection_mismatch_names_file_and_field():
    tmp = Path(tempfile.mkdtemp())
    try:
        shutil.copytree(ROOT / "data", tmp / "data")
        shutil.copytree(ROOT / ".github", tmp / ".github")
        (tmp / "docs").mkdir()
        (tmp / "LICENSE").write_text("test licence\n", encoding="utf-8")
        generated = run(["--root", str(tmp), "generate"], tmp)
        assert generated.returncode == 0, generated.stdout + generated.stderr
        manifest = json.loads((tmp / "data" / "manifest.json").read_text(encoding="utf-8"))
        manifest["active"] = manifest["active"] + 1
        manifest["counts"]["active"] = manifest["active"]
        (tmp / "data" / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        readme = (tmp / "README.md").read_text(encoding="utf-8").replace("Active programs:", "Active programs: stale", 1)
        (tmp / "README.md").write_text(readme, encoding="utf-8")
        checked = run(["--root", str(tmp), "validate"], tmp)
        assert checked.returncode != 0
        text = checked.stdout + checked.stderr
        assert "data/manifest.json active:" in text
        assert "README.md" in text
    finally:
        shutil.rmtree(tmp)
