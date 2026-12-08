# -*- coding: utf-8 -*-
"""Build a portable ZIP without bytecode, personal data, or local test results."""
import argparse
import os
import pathlib
import tempfile
import zipfile


def build(destination):
    root = pathlib.Path(__file__).resolve().parents[1]
    destination = pathlib.Path(destination).resolve()
    if destination == root or root in destination.parents:
        raise ValueError("Write release archives outside the source package directory.")
    for required in ("scripts/maya_guide/__init__.py", "scripts/maya_guide/data/knowledge.json", "install.ps1", "drag_install.py"):
        if not (root / required).is_file():
            raise ValueError("Incomplete release source: " + required)
    destination.parent.mkdir(parents=True, exist_ok=True)
    excluded = {".git", ".venv", "__pycache__", ".pytest_cache", "dist"}
    handle, temporary = tempfile.mkstemp(prefix=".mlg-release-", suffix=".tmp", dir=str(destination.parent))
    os.close(handle)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(root.rglob("*")):
                relative = path.relative_to(root)
                if any(part in excluded for part in relative.parts):
                    continue
                if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 0x400:
                    raise ValueError("Release source contains a symlink: " + str(relative))
                if not path.is_file():
                    continue
                if path.suffix in (".pyc", ".pyo", ".log", ".zip") or path.name in ("user_knowledge.json", ".maya-learning-guide-install.json"):
                    continue
                archive.write(str(path), str(pathlib.Path("MayaLearningGuide") / relative))
        os.replace(temporary, str(destination))
    finally:
        if os.path.isfile(temporary):
            os.remove(temporary)
    print(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", default=str(pathlib.Path(__file__).resolve().parents[2] / "MayaLearningGuide-0.2.2.zip"))
    build(parser.parse_args().destination)
