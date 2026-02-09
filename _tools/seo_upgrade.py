"""
seo_upgrade.py — Add SEO fields to all existing YAML sidecar files.
Generates alt_text, description, and keywords from filename + category.

Usage:
    python seo_upgrade.py --dry-run    # preview changes
    python seo_upgrade.py              # update all sidecars
"""
import os
import sys
import re
import argparse
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

MEDIA_VAULT = Path(r"O:\_Theophysics_Media")
SKIP_DIRS = {'.obsidian', '_site', '.git', 'node_modules'}

# Keyword mappings — enrich based on category and filename patterns
CATEGORY_KEYWORDS = {
    'equations': ['theophysics', 'mathematical framework', 'logos field', 'master equation', 'physics theology'],
    'theology': ['theophysics', 'theology', 'logos field', 'divine', 'spiritual physics', 'consciousness'],
    'diagrams': ['theophysics', 'physics diagram', 'scientific visualization', 'quantum mechanics', 'information theory'],
    'charts': ['theophysics', 'data visualization', 'coherence analysis', 'scientific chart'],
    'papers': ['theophysics', 'academic paper', 'logos field research', 'physics theology paper'],
    'social': ['theophysics', 'social media', 'moral coherence', 'cultural analysis'],
    'axioms': ['theophysics', 'axiom chain', 'foundational axiom', 'logos field'],
    'misc': ['theophysics'],
}

# Pattern-based keyword enrichment
PATTERN_KEYWORDS = {
    r'[Tt]rinity': ['Trinity', 'triune', 'Father Son Holy Spirit'],
    r'[Qq]uantum': ['quantum mechanics', 'quantum physics', 'wave function'],
    r'[Ee]ntangle': ['quantum entanglement', 'nonlocality'],
    r'[Dd]ecoher': ['decoherence', 'quantum measurement', 'wave collapse'],
    r'[Cc]oherence': ['coherence', 'phase coherence', 'unified field'],
    r'[Cc]onsciousness': ['consciousness', 'hard problem', 'integrated information'],
    r'[Gg]ravity|[Gg]ravit': ['gravity', 'general relativity', 'spacetime curvature'],
    r'[Ss]alvation': ['salvation', 'soteriology', 'redemption'],
    r'[Hh]oly.?[Ss]pirit': ['Holy Spirit', 'pneumatology', 'divine presence'],
    r'[Jj]esus|[Cc]hrist': ['Jesus Christ', 'Christology', 'incarnation'],
    r'[Ll]ogos': ['Logos', 'divine word', 'logos field theory'],
    r'[Ss]oul': ['soul', 'consciousness field', 'phi function'],
    r'[Mm]oral': ['moral framework', 'ethical coherence', 'virtue'],
    r'[Ff]ruit': ['fruits of the spirit', 'spiritual measurement', 'virtue quantification'],
    r'[Ll]agrang': ['Lagrangian', 'action principle', 'variational mechanics'],
    r'[Hh]amilton': ['Hamiltonian', 'energy operator', 'quantum operator'],
    r'[Ee]ntropy': ['entropy', 'information entropy', 'thermodynamics'],
    r'[Ss]in|[Aa]dvers': ['adversarial field', 'sin operator', 'moral entropy'],
    r'[Gg]race': ['grace', 'divine grace', 'grace bridge operator'],
    r'[Pp]hase': ['phase transition', 'critical point', 'symmetry breaking'],
}


def make_alt_text(title: str, category: str) -> str:
    """Generate descriptive alt text for SEO."""
    cat_label = {
        'equations': 'Mathematical equation diagram',
        'theology': 'Theological framework visualization',
        'diagrams': 'Scientific diagram',
        'charts': 'Data analysis chart',
        'papers': 'Research paper figure',
        'social': 'Social analysis figure',
        'axioms': 'Axiom chain diagram',
        'misc': 'Image',
    }
    prefix = cat_label.get(category, 'Image')
    return f"{prefix}: {title} — Theophysics framework by David Lowe"


def make_description(title: str, category: str) -> str:
    """Generate meta description for the image page."""
    cat_desc = {
        'equations': 'from the Theophysics master equation framework unifying physics, consciousness, and theology through the Logos Field',
        'theology': 'from the Theophysics theological framework mapping divine attributes through information theory and quantum mechanics',
        'diagrams': 'from the Theophysics framework bridging physics, consciousness, and theology',
        'charts': 'from Theophysics coherence analysis and empirical validation',
        'papers': 'from the Theophysics research paper series on Logos Field theory',
        'social': 'from Theophysics cultural and moral coherence analysis',
        'axioms': 'from the 188-axiom Theophysics chain unifying physics and theology',
        'misc': 'from the Theophysics framework',
    }
    suffix = cat_desc.get(category, 'from the Theophysics framework')
    return f"{title} — {suffix}. By David Lowe."


def extract_keywords(title: str, category: str) -> list:
    """Build keyword list from category + pattern matching."""
    kw = list(CATEGORY_KEYWORDS.get(category, ['theophysics']))

    for pattern, words in PATTERN_KEYWORDS.items():
        if re.search(pattern, title):
            kw.extend(words)

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for k in kw:
        kl = k.lower()
        if kl not in seen:
            seen.add(kl)
            unique.append(k)

    return unique[:12]  # Cap at 12 keywords


def upgrade_sidecar(filepath: Path, dry_run: bool) -> bool:
    """Add SEO fields to a sidecar .md file. Returns True if modified."""
    content = filepath.read_text(encoding='utf-8')

    # Skip if already has alt_text
    if 'alt_text:' in content:
        return False

    # Parse existing YAML
    if not content.startswith('---'):
        return False

    # Extract title and category from existing YAML
    title_match = re.search(r'^title:\s*"(.+?)"', content, re.MULTILINE)
    cat_match = re.search(r'^category:\s*(\S+)', content, re.MULTILINE)

    if not title_match:
        return False

    title = title_match.group(1)
    category = cat_match.group(1) if cat_match else 'misc'

    # Generate SEO fields
    alt_text = make_alt_text(title, category)
    description = make_description(title, category)
    keywords = extract_keywords(title, category)

    # Insert SEO fields before the closing ---
    # Find the second --- (end of frontmatter)
    parts = content.split('---', 2)
    if len(parts) < 3:
        return False

    yaml_block = parts[1]
    body = parts[2]

    kw_yaml = '\n'.join(f'  - {k}' for k in keywords)

    seo_block = f"""
alt_text: "{alt_text}"
description: "{description}"
keywords:
{kw_yaml}
author: "David Lowe"
site: "theophysics.org"
license: "All rights reserved"
"""

    new_content = f"---{yaml_block}{seo_block}---{body}"

    if not dry_run:
        filepath.write_text(new_content, encoding='utf-8')

    return True


def main():
    ap = argparse.ArgumentParser(description="Upgrade sidecars with SEO fields")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    print("\n  SEO UPGRADE — YAML Sidecars")
    print("  " + "=" * 35)
    print(f"  Mode: {'DRY RUN' if args.dry_run else 'UPDATE'}\n")

    updated = 0
    skipped = 0
    total = 0

    for root, dirs, files in os.walk(MEDIA_VAULT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if not f.endswith('.md'):
                continue
            if f in ('README.md', 'OVERVIEW.md'):
                continue

            total += 1
            p = Path(root) / f
            if upgrade_sidecar(p, args.dry_run):
                updated += 1
            else:
                skipped += 1

    print(f"  Total sidecars:  {total}")
    print(f"  Updated:         {updated}")
    print(f"  Skipped (done):  {skipped}")

    if args.dry_run:
        print(f"\n  DRY RUN. Run without --dry-run to apply.\n")
    else:
        print(f"\n  Done. {updated} sidecars now have SEO metadata.\n")


if __name__ == "__main__":
    main()
