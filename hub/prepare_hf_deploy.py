"""
Prepares a clean, lightweight, drag-and-drop ready bundle in hub/hf_space_bundle/
containing ONLY what Hugging Face Spaces (Docker SDK) needs—no node_modules,
no local SQLite DB, and no drone dataset weights.
"""

import shutil
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent
BUNDLE_DIR = HUB_DIR / "hf_space_bundle"


def build_bundle():
    BUNDLE_DIR.mkdir(parents=True, exist_ok=True)
    for item in BUNDLE_DIR.iterdir():
        if item.name == ".git":
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()

    # Top-level HF files
    shutil.copy2(HUB_DIR / "Dockerfile", BUNDLE_DIR / "Dockerfile")
    shutil.copy2(HUB_DIR / "SPACE_README.md", BUNDLE_DIR / "README.md")
    shutil.copy2(HUB_DIR / "requirements.txt", BUNDLE_DIR / "requirements.txt")
    (BUNDLE_DIR / ".gitignore").write_text(
        "__pycache__/\n*.pyc\n*.db\nnode_modules/\ndist/\n.env\n",
        encoding="utf-8",
    )

    # hub/__init__.py + hub/backend
    bundle_hub = BUNDLE_DIR / "hub"
    bundle_hub.mkdir()
    shutil.copy2(HUB_DIR / "__init__.py", bundle_hub / "__init__.py")
    shutil.copytree(
        HUB_DIR / "backend",
        bundle_hub / "backend",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    # hub/frontend (source + package files + public PWA assets, skipping node_modules & dist)
    shutil.copytree(
        HUB_DIR / "frontend",
        bundle_hub / "frontend",
        ignore=shutil.ignore_patterns("node_modules", "dist", ".vite"),
    )

    files = [p for p in BUNDLE_DIR.rglob("*") if p.is_file()]
    total_kb = sum(p.stat().st_size for p in files) / 1024.0
    print(f"Created Hugging Face Space bundle at: {BUNDLE_DIR}")
    print(f"Total files: {len(files)} | Total size: {total_kb:.1f} KB")


if __name__ == "__main__":
    build_bundle()
