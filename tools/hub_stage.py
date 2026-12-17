"""Stage a self-contained copy of the verifiers package for `prime env push`.

`prime env push` builds the wheel from the folder it runs in and also uploads that folder as the
source archive. taskset/ alone pulls the tasks in from ../tasks at build time, so its source
archive would not build on its own. This script copies taskset/ to OUT_DIR, puts the four task
directories (without solution/) inside the package as fpu_repair/tasks/, and drops the
force-include section, so OUT_DIR builds the same wheel by itself.

    python tools/hub_stage.py OUT_DIR [REGISTRY]
    cd OUT_DIR && prime env push

OUT_DIR must not exist and must be outside the repository. REGISTRY (e.g.
ghcr.io/<owner>/fpu-repair) becomes the default of env.taskset.registry in the staged copy only,
so the published package runs without extra config; the repository keeps no default.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ("fpu-mul-round", "fpu-add-cancel", "fpu-convert", "fpu-release")
PARTS = ("task.toml", "instruction.md", "environment", "tests")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info", "dist", "build")


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    registry = sys.argv[2] if len(sys.argv) == 3 else None
    out = Path(sys.argv[1]).resolve()
    if out.exists():
        sys.exit(f"{out} already exists")
    if ROOT in out.parents:
        sys.exit("stage outside the repository (its .gitignore would filter the archive)")
    shutil.copytree(ROOT / "taskset", out, ignore=IGNORE)
    for task in TASKS:
        for part in PARTS:
            src = ROOT / "tasks" / task / part
            dst = out / "fpu_repair" / "tasks" / task / part
            if src.is_dir():
                shutil.copytree(src, dst, ignore=IGNORE)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    pyproject = out / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    cut = text.index("# The Harbor task directories ship")
    pyproject.write_text(text[:cut].rstrip() + "\n", encoding="utf-8", newline="\n")
    if registry:
        taskset = out / "fpu_repair" / "taskset.py"
        code = taskset.read_text(encoding="utf-8")
        old = "    registry: str | None = None\n"
        assert code.count(old) == 1
        code = code.replace(old, f"    registry: str | None = {registry!r}\n")
        taskset.write_text(code, encoding="utf-8", newline="\n")
        readme = out / "README.md"
        doc = readme.read_text(encoding="utf-8")
        doc = doc.replace("ghcr.io/<owner>/fpu-repair", registry)
        doc += f"\nThe images are public at {registry}; that registry is the default here.\n"
        readme.write_text(doc, encoding="utf-8", newline="\n")
    files = sum(1 for p in out.rglob("*") if p.is_file())
    print(f"staged {files} files in {out}")


if __name__ == "__main__":
    main()
