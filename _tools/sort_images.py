"""
sort_images.py — Scan Theophysics v3 vault for images,
copy to Media vault with proper folder sorting + YAML sidecar .md files.

Usage:
    python sort_images.py --dry-run    # preview what would happen
    python sort_images.py              # do it
"""
import os
import sys
import shutil
import hashlib
import argparse
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

V3_VAULT = Path(r"O:\_Theophysics_v3")
MEDIA_VAULT = Path(r"O:\_Theophysics_Media")
IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.bmp', '.avif'}
SKIP_DIRS = {'.obsidian', '_site', '.git', 'node_modules', '_Theophysics_Media'}

# ── Classification rules ──────────────────────────────────────
# Maps source path patterns → destination folder in Media vault

RULES = [
    # Master Equation SVGs/diagrams
    (lambda rel: '03_MASTER_EQUATION' in rel and '_Media' in rel, 'Equations'),
    (lambda rel: 'MASTER_EQUATION' in rel, 'Equations'),

    # Paper assets
    (lambda rel: 'PAPERS' in rel, 'Papers'),
    (lambda rel: '10_PAPERS' in rel, 'Papers'),
    (lambda rel: '01_LOGOS_PAPERS' in rel, 'Papers'),

    # Axiom-related
    (lambda rel: '01_AXIOMS' in rel, 'Axioms'),
    (lambda rel: 'FUNDAMENTAL_AXIOMS' in rel, 'Axioms'),
    (lambda rel: '01_DISCOVERY' in rel, 'Axioms'),

    # Trinity
    (lambda rel: 'Trinity' in rel, 'Theology'),

    # Theology
    (lambda rel: 'Theology' in rel, 'Theology'),

    # Physics diagrams
    (lambda rel: 'Physics' in rel, 'Diagrams'),
    (lambda rel: 'SCIENTIFIC_CONVERGENCE' in rel, 'Diagrams'),

    # System / charts / outputs
    (lambda rel: 'System' in rel and '05_CANONICAL' in rel, 'Diagrams'),
    (lambda rel: 'outputs' in rel, 'Charts'),
    (lambda rel: 'INBOX' in rel, 'Charts'),

    # Social / content
    (lambda rel: '06_CONTENT' in rel, 'Social'),
    (lambda rel: 'Moral_Decline' in rel, 'Social'),
    (lambda rel: 'Substack' in rel, 'Social'),
    (lambda rel: 'TikTok' in rel, 'Social'),
]


def classify(rel_path: str) -> str:
    """Determine destination folder based on source path."""
    for test, folder in RULES:
        if test(rel_path):
            return folder
    return 'Misc'


def clean_name(filename: str) -> str:
    """Clean up a filename for readability."""
    stem = Path(filename).stem
    ext = Path(filename).suffix.lower()

    # Replace underscores and hyphens with spaces for the sidecar title
    # but keep the actual filename as-is (just lowercase the extension)
    return stem + ext


def file_hash(path: Path) -> str:
    """Quick MD5 for dedup."""
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def make_title(filename: str) -> str:
    """Convert filename to a human-readable title."""
    stem = Path(filename).stem
    # Remove common prefixes like numbers
    title = stem
    # Replace separators with spaces
    for ch in ['_', '-']:
        title = title.replace(ch, ' ')
    # Clean up multiple spaces
    title = ' '.join(title.split())
    return title.strip()


def make_sidecar(image_name: str, dest_folder: str, source_path: str,
                 file_size: int, image_hash: str) -> str:
    """Generate YAML sidecar .md content for an image."""
    title = make_title(image_name)
    ext = Path(image_name).suffix.lower()
    now = datetime.now().strftime('%Y-%m-%d')

    # Determine media type
    if ext == '.svg':
        media_type = 'vector'
    elif ext in ('.gif',):
        media_type = 'animation'
    elif ext in ('.webp', '.avif'):
        media_type = 'photo-modern'
    else:
        media_type = 'raster'

    source_rel = str(Path(source_path).relative_to(V3_VAULT)).replace('\\', '/')

    return f"""---
title: "{title}"
image: "[[{image_name}]]"
category: {dest_folder.lower()}
media_type: {media_type}
format: "{ext.lstrip('.')}"
size_bytes: {file_size}
source: "{source_rel}"
date_added: {now}
status: draft
tags:
  - media
  - {dest_folder.lower()}
---

# {title}

![[{image_name}]]

**Source:** `{source_rel}`
**Format:** {ext.lstrip('.')} | **Size:** {file_size:,} bytes
"""


def main():
    ap = argparse.ArgumentParser(description="Sort & catalog v3 vault images")
    ap.add_argument("--dry-run", action="store_true", help="Preview without copying")
    args = ap.parse_args()

    print("\n  THEOPHYSICS MEDIA — IMAGE SORTER")
    print("  " + "=" * 40)
    print(f"  Source: {V3_VAULT}")
    print(f"  Target: {MEDIA_VAULT}")
    print(f"  Mode:   {'DRY RUN' if args.dry_run else 'COPY + CATALOG'}")
    print()

    # Scan v3 vault for images
    images = []
    for root, dirs, files in os.walk(V3_VAULT):
        # Skip internal dirs
        rel_root = str(Path(root).relative_to(V3_VAULT))
        if any(skip in rel_root for skip in SKIP_DIRS):
            continue
        for f in files:
            if Path(f).suffix.lower() in IMAGE_EXTS:
                p = Path(root) / f
                images.append({
                    'name': f,
                    'path': p,
                    'rel': str(p.relative_to(V3_VAULT)),
                    'size': p.stat().st_size,
                })

    print(f"  Found {len(images)} images in v3 vault\n")

    # Classify
    plan = {}  # dest_folder -> list of image dicts
    for img in images:
        dest = classify(img['rel'])
        plan.setdefault(dest, []).append(img)

    # Dedup by hash
    seen_hashes = {}
    dupes = 0
    unique_plan = {}

    for folder, imgs in plan.items():
        unique = []
        for img in imgs:
            h = file_hash(img['path'])
            if h in seen_hashes:
                dupes += 1
                continue
            seen_hashes[h] = img['path']
            img['hash'] = h
            unique.append(img)
        if unique:
            unique_plan[folder] = unique

    print(f"  Duplicates removed: {dupes}")
    total_unique = sum(len(v) for v in unique_plan.values())
    print(f"  Unique images to copy: {total_unique}\n")

    # Show plan
    for folder in sorted(unique_plan.keys()):
        imgs = unique_plan[folder]
        total_size = sum(i['size'] for i in imgs)
        print(f"  {folder}/ ({len(imgs)} images, {total_size // 1024:,}KB)")
        for img in imgs[:3]:
            print(f"    {img['name']}")
        if len(imgs) > 3:
            print(f"    ... +{len(imgs) - 3} more")
        print()

    if args.dry_run:
        print("  DRY RUN complete. Run without --dry-run to execute.\n")
        return

    # Execute: copy images + create sidecars
    copied = 0
    sidecars = 0

    for folder, imgs in sorted(unique_plan.items()):
        dest_dir = MEDIA_VAULT / folder
        dest_dir.mkdir(parents=True, exist_ok=True)

        for img in imgs:
            # Handle name collisions
            dest_file = dest_dir / clean_name(img['name'])
            if dest_file.exists():
                stem = dest_file.stem
                ext = dest_file.suffix
                counter = 2
                while dest_file.exists():
                    dest_file = dest_dir / f"{stem}_{counter}{ext}"
                    counter += 1

            # Copy image
            shutil.copy2(img['path'], dest_file)
            copied += 1

            # Create sidecar .md
            sidecar_name = dest_file.stem + ".md"
            sidecar_path = dest_dir / sidecar_name
            sidecar_content = make_sidecar(
                dest_file.name, folder, str(img['path']),
                img['size'], img['hash']
            )
            sidecar_path.write_text(sidecar_content, encoding='utf-8')
            sidecars += 1

    print(f"  Copied {copied} images")
    print(f"  Created {sidecars} YAML sidecar files")
    print(f"\n  Done. Media vault ready at: {MEDIA_VAULT}\n")


if __name__ == "__main__":
    main()
