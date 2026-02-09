"""
build.py — Theophysics Media Gallery Builder (SEO Edition)

Scans the vault for images + YAML sidecars, generates:
  - index.html        (gallery home with all images)
  - /img/<slug>.html  (individual image pages with Schema.org + OG tags)
  - sitemap.xml       (for Google crawling)
  - robots.txt

Featured images (_featured/) appear at the top of the gallery.

Usage:
    python build.py              # build into _site/
    python build.py --open       # build and open in browser
    python build.py --domain X   # set canonical domain (default: theophysics-media.pages.dev)
"""
import os
import sys
import re
import shutil
import argparse
import webbrowser
from pathlib import Path
from datetime import datetime
from xml.sax.saxutils import escape as xml_escape
from html import escape as html_escape

sys.stdout.reconfigure(encoding='utf-8')

VAULT = Path(__file__).parent
SITE_DIR = VAULT / "_site"
IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.bmp', '.avif'}
SKIP_DIRS = {'.obsidian', '_site', '.git', 'node_modules'}
DEFAULT_DOMAIN = "theophysics-media.pages.dev"


# ── YAML parser (lightweight, no dependency) ──────────────────

def parse_yaml_frontmatter(md_path: Path) -> dict:
    """Parse YAML frontmatter from a sidecar .md file."""
    try:
        text = md_path.read_text(encoding='utf-8')
    except Exception:
        return {}

    if not text.startswith('---'):
        return {}

    parts = text.split('---', 2)
    if len(parts) < 3:
        return {}

    yaml_text = parts[1]
    data = {}
    current_key = None
    current_list = None

    for line in yaml_text.strip().split('\n'):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue

        # List item
        if stripped.startswith('- ') and current_key:
            if current_list is None:
                current_list = []
                data[current_key] = current_list
            current_list.append(stripped[2:].strip().strip('"').strip("'"))
            continue

        # Key: value
        if ':' in stripped:
            current_list = None
            key, _, val = stripped.partition(':')
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            current_key = key
            if val:
                data[key] = val
            else:
                data[key] = None

    return data


# ── Image scanner ─────────────────────────────────────────────

def find_images_with_meta(root: Path, domain: str):
    """Find all images + their YAML sidecar metadata."""
    featured = []
    folders = {}

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in IMAGE_EXTS:
            continue

        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue

        rel_str = str(rel).replace("\\", "/")

        # Look for sidecar .md
        sidecar = path.with_suffix('.md')
        meta = parse_yaml_frontmatter(sidecar) if sidecar.exists() else {}

        # Build slug for individual page
        slug = rel.stem
        # Ensure unique slug by prepending folder
        folder_name = rel.parts[0] if len(rel.parts) > 1 else "root"
        if folder_name == "_featured":
            folder_name = "featured"
        full_slug = f"{folder_name}-{slug}".lower()
        full_slug = re.sub(r'[^a-z0-9-]', '-', full_slug)
        full_slug = re.sub(r'-+', '-', full_slug).strip('-')

        entry = {
            'path': rel_str,
            'slug': full_slug,
            'title': meta.get('title', rel.stem.replace('_', ' ').replace('-', ' ')),
            'alt_text': meta.get('alt_text', rel.stem.replace('_', ' ')),
            'description': meta.get('description', ''),
            'keywords': meta.get('keywords', []) if isinstance(meta.get('keywords'), list) else [],
            'category': meta.get('category', folder_name),
            'author': meta.get('author', 'David Lowe'),
            'format': path.suffix.lower().lstrip('.'),
            'size': path.stat().st_size,
            'page_url': f"https://{domain}/img/{full_slug}.html",
            'image_url': f"https://{domain}/{rel_str}",
        }

        if rel.parts[0] == "_featured":
            featured.append(entry)
        else:
            folder = rel.parts[0] if len(rel.parts) > 1 else "Root"
            folders.setdefault(folder, []).append(entry)

    return featured, folders


# ── Individual image page ─────────────────────────────────────

def generate_image_page(entry: dict, domain: str) -> str:
    """Generate an individual HTML page for one image with full SEO."""
    t = html_escape(entry['title'])
    alt = html_escape(entry['alt_text'])
    desc = html_escape(entry['description']) or f"{t} — Theophysics framework visualization by David Lowe"
    kw = ', '.join(entry['keywords'][:10]) if entry['keywords'] else 'theophysics, physics, theology, consciousness'
    img_url = entry['image_url']
    page_url = entry['page_url']
    cat = html_escape(entry['category'])

    # Schema.org JSON-LD
    schema = f"""{{
    "@context": "https://schema.org",
    "@type": "ImageObject",
    "name": "{t}",
    "description": "{desc}",
    "contentUrl": "{img_url}",
    "url": "{page_url}",
    "author": {{
      "@type": "Person",
      "name": "{html_escape(entry['author'])}"
    }},
    "creator": {{
      "@type": "Person",
      "name": "{html_escape(entry['author'])}"
    }},
    "copyrightHolder": {{
      "@type": "Person",
      "name": "{html_escape(entry['author'])}"
    }},
    "keywords": "{kw}",
    "encodingFormat": "image/{entry['format']}",
    "isPartOf": {{
      "@type": "CreativeWork",
      "name": "Theophysics Framework",
      "url": "https://{domain}"
    }}
  }}"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{t} — Theophysics Media</title>
  <meta name="description" content="{desc}">
  <meta name="keywords" content="{kw}">
  <meta name="author" content="{html_escape(entry['author'])}">
  <link rel="canonical" href="{page_url}">

  <!-- Open Graph -->
  <meta property="og:type" content="article">
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{desc}">
  <meta property="og:image" content="{img_url}">
  <meta property="og:url" content="{page_url}">
  <meta property="og:site_name" content="Theophysics Media">

  <!-- Twitter Card -->
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{t}">
  <meta name="twitter:description" content="{desc}">
  <meta name="twitter:image" content="{img_url}">

  <!-- Schema.org -->
  <script type="application/ld+json">
  {schema}
  </script>

  <style>
    :root {{ --bg: #0a0a0f; --surface: #14141f; --border: #2a2a3a; --text: #e0e0e8; --accent: #7b68ee; }}
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ background: var(--bg); color: var(--text); font-family: 'Segoe UI', system-ui, sans-serif; min-height: 100vh; }}
    .back {{ display: inline-block; padding: 1rem 1.5rem; color: var(--accent); text-decoration: none; font-size: 0.9rem; }}
    .back:hover {{ text-decoration: underline; }}
    main {{ max-width: 1000px; margin: 0 auto; padding: 1rem; }}
    h1 {{ font-size: 1.4rem; font-weight: 400; margin-bottom: 0.5rem; }}
    .meta {{ color: #888; font-size: 0.85rem; margin-bottom: 1.5rem; }}
    .meta span {{ margin-right: 1.5rem; }}
    .image-wrap {{ text-align: center; margin: 1rem 0; }}
    .image-wrap img {{ max-width: 100%; max-height: 80vh; border-radius: 6px; border: 1px solid var(--border); }}
    .desc {{ color: #aaa; margin-top: 1.5rem; line-height: 1.6; }}
    .tags {{ margin-top: 1rem; }}
    .tag {{ display: inline-block; background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 0.2rem 0.6rem; margin: 0.2rem; font-size: 0.78rem; color: var(--accent); }}
  </style>
</head>
<body>
  <a class="back" href="/">&larr; Back to Gallery</a>
  <main>
    <h1>{t}</h1>
    <div class="meta">
      <span>Category: {cat}</span>
      <span>Format: {entry['format'].upper()}</span>
      <span>By {html_escape(entry['author'])}</span>
    </div>
    <div class="image-wrap">
      <img src="../{html_escape(entry['path'])}" alt="{alt}">
    </div>
    <p class="desc">{desc}</p>
    <div class="tags">
      {''.join(f'<span class="tag">{html_escape(k)}</span>' for k in (entry["keywords"] if isinstance(entry["keywords"], list) else []))}
    </div>
  </main>
</body>
</html>"""


# ── Gallery home page ─────────────────────────────────────────

def build_gallery_html(featured, folders, domain):
    """Generate the main gallery index.html with SEO."""
    total = len(featured) + sum(len(v) for v in folders.values())
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    def make_card(entry, is_featured=False):
        t = html_escape(entry['title'])
        alt = html_escape(entry['alt_text'])
        cls = 'card featured' if is_featured else 'card'
        return (
            f'        <a class="{cls}" href="img/{html_escape(entry["slug"])}.html">'
            f'<img src="{html_escape(entry["path"])}" alt="{alt}" loading="lazy">'
            f'<div class="label">{t}</div></a>'
        )

    sections = []

    if featured:
        cards = "\n".join(make_card(e, True) for e in featured)
        sections.append(f"""
    <section id="featured">
      <h2>Featured</h2>
      <div class="grid">\n{cards}
      </div>
    </section>""")

    for folder_name in sorted(folders.keys()):
        imgs = folders[folder_name]
        cards = "\n".join(make_card(e) for e in imgs)
        fid = folder_name.lower().replace(' ', '-')
        sections.append(f"""
    <section id="{fid}">
      <h2>{html_escape(folder_name)} ({len(imgs)})</h2>
      <div class="grid">\n{cards}
      </div>
    </section>""")

    all_sections = "\n".join(sections)

    nav_items = []
    if featured:
        nav_items.append('<a href="#featured">Featured</a>')
    for fn in sorted(folders.keys()):
        fid = fn.lower().replace(' ', '-')
        nav_items.append(f'<a href="#{fid}">{fn}</a>')
    nav_html = " | ".join(nav_items)

    # Collect all keywords for the home page
    all_kw = set()
    for entries in [featured] + list(folders.values()):
        for e in entries:
            if isinstance(e.get('keywords'), list):
                all_kw.update(e['keywords'][:3])
    kw_str = ', '.join(list(all_kw)[:20])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Theophysics Media — Visual Framework Gallery</title>
  <meta name="description" content="Visual gallery of the Theophysics framework: {total} diagrams, equations, and theological visualizations unifying physics, consciousness, and theology through the Logos Field. By David Lowe.">
  <meta name="keywords" content="{html_escape(kw_str)}">
  <meta name="author" content="David Lowe">
  <link rel="canonical" href="https://{domain}/">

  <!-- Open Graph -->
  <meta property="og:type" content="website">
  <meta property="og:title" content="Theophysics Media Gallery">
  <meta property="og:description" content="Visual framework gallery: {total} diagrams unifying physics, consciousness, and theology through the Logos Field.">
  <meta property="og:url" content="https://{domain}/">
  <meta property="og:site_name" content="Theophysics Media">

  <!-- Twitter Card -->
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="Theophysics Media Gallery">
  <meta name="twitter:description" content="{total} framework visualizations — physics, consciousness, theology unified.">

  <!-- Schema.org -->
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    "name": "Theophysics Media Gallery",
    "description": "Visual gallery of the Theophysics framework unifying physics, consciousness, and theology",
    "url": "https://{domain}/",
    "author": {{
      "@type": "Person",
      "name": "David Lowe"
    }},
    "numberOfItems": {total},
    "isPartOf": {{
      "@type": "CreativeWork",
      "name": "Theophysics Framework"
    }}
  }}
  </script>

  <style>
    :root {{
      --bg: #0a0a0f;
      --surface: #14141f;
      --border: #2a2a3a;
      --text: #e0e0e8;
      --accent: #7b68ee;
      --gold: #d4a843;
    }}
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      background: var(--bg);
      color: var(--text);
      font-family: 'Segoe UI', system-ui, sans-serif;
      min-height: 100vh;
    }}
    header {{
      text-align: center;
      padding: 2.5rem 1rem 1rem;
      border-bottom: 1px solid var(--border);
    }}
    header h1 {{
      font-size: 1.8rem;
      font-weight: 300;
      letter-spacing: 0.15em;
      text-transform: uppercase;
    }}
    header h1 span {{ color: var(--accent); }}
    .tagline {{
      color: #888;
      font-size: 0.9rem;
      margin-top: 0.3rem;
    }}
    .stats {{
      color: #666;
      font-size: 0.8rem;
      margin-top: 0.3rem;
    }}
    nav {{
      text-align: center;
      padding: 0.8rem 1rem;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      font-size: 0.85rem;
    }}
    nav a {{
      color: var(--accent);
      text-decoration: none;
      padding: 0.2rem 0.5rem;
    }}
    nav a:hover {{ text-decoration: underline; }}
    section {{
      max-width: 1400px;
      margin: 0 auto;
      padding: 2rem 1rem;
    }}
    section h2 {{
      font-size: 1.2rem;
      font-weight: 400;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      margin-bottom: 1rem;
      padding-bottom: 0.4rem;
      border-bottom: 1px solid var(--border);
    }}
    #featured h2 {{ color: var(--gold); border-color: var(--gold); }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: 1rem;
    }}
    .card {{
      display: block;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow: hidden;
      text-decoration: none;
      transition: transform 0.2s, border-color 0.2s;
    }}
    .card:hover {{
      transform: translateY(-3px);
      border-color: var(--accent);
    }}
    .card.featured {{ border-color: var(--gold); }}
    .card.featured:hover {{ border-color: #e8c05a; }}
    .card img {{
      width: 100%;
      aspect-ratio: 4/3;
      object-fit: cover;
      display: block;
    }}
    .card .label {{
      padding: 0.5rem 0.7rem;
      font-size: 0.78rem;
      color: #aaa;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    footer {{
      text-align: center;
      padding: 2rem 1rem;
      color: #555;
      font-size: 0.8rem;
      border-top: 1px solid var(--border);
    }}
    footer a {{ color: var(--accent); text-decoration: none; }}
    @media (max-width: 600px) {{
      .grid {{ grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }}
      header h1 {{ font-size: 1.3rem; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Theophysics <span>Media</span></h1>
    <div class="tagline">Visual framework unifying physics, consciousness, and theology</div>
    <div class="stats">{total} images | By David Lowe | Built {now}</div>
  </header>
  <nav>{nav_html}</nav>
{all_sections}
  <footer>
    &copy; {datetime.now().year} David Lowe — Theophysics Framework
  </footer>
</body>
</html>"""


# ── Sitemap generator ─────────────────────────────────────────

def generate_sitemap(featured, folders, domain):
    """Generate sitemap.xml for Google."""
    now = datetime.now().strftime("%Y-%m-%d")
    urls = [f"""  <url>
    <loc>https://{domain}/</loc>
    <lastmod>{now}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>"""]

    all_entries = list(featured)
    for imgs in folders.values():
        all_entries.extend(imgs)

    for entry in all_entries:
        urls.append(f"""  <url>
    <loc>{xml_escape(entry['page_url'])}</loc>
    <lastmod>{now}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
    <image:image>
      <image:loc>{xml_escape(entry['image_url'])}</image:loc>
      <image:title>{xml_escape(entry['title'])}</image:title>
      <image:caption>{xml_escape(entry.get('description', entry['title']))}</image:caption>
    </image:image>
  </url>""")

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
{chr(10).join(urls)}
</urlset>"""


# ── Main build ────────────────────────────────────────────────

def build_site(domain: str):
    """Build the full static site."""
    print("  Scanning for images + metadata...")
    featured, folders = find_images_with_meta(VAULT, domain)

    print(f"  Featured: {len(featured)}")
    for name, imgs in sorted(folders.items()):
        print(f"  {name}: {len(imgs)}")

    total = len(featured) + sum(len(v) for v in folders.values())
    print(f"  Total: {total} images")
    print()

    # Clean _site
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir()
    (SITE_DIR / "img").mkdir()

    # Generate gallery index
    html = build_gallery_html(featured, folders, domain)
    (SITE_DIR / "index.html").write_text(html, encoding="utf-8")
    print("  Generated: index.html")

    # Generate individual image pages
    all_entries = list(featured)
    for imgs in folders.values():
        all_entries.extend(imgs)

    for entry in all_entries:
        page_html = generate_image_page(entry, domain)
        page_path = SITE_DIR / "img" / f"{entry['slug']}.html"
        page_path.write_text(page_html, encoding="utf-8")

    print(f"  Generated: {len(all_entries)} individual image pages in /img/")

    # Generate sitemap.xml
    sitemap = generate_sitemap(featured, folders, domain)
    (SITE_DIR / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    print("  Generated: sitemap.xml")

    # Generate robots.txt
    robots = f"""User-agent: *
Allow: /
Sitemap: https://{domain}/sitemap.xml
"""
    (SITE_DIR / "robots.txt").write_text(robots, encoding="utf-8")
    print("  Generated: robots.txt")

    # Copy images preserving paths
    copied = 0
    for entry in all_entries:
        src = VAULT / entry['path']
        dst = SITE_DIR / entry['path']
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1

    print(f"  Copied {copied} images")
    print(f"\n  Build complete: {SITE_DIR}")
    print(f"  Domain: https://{domain}/")
    return total


def main():
    ap = argparse.ArgumentParser(description="Theophysics Media Gallery Builder (SEO)")
    ap.add_argument("--open", action="store_true", help="Open in browser after build")
    ap.add_argument("--domain", default=DEFAULT_DOMAIN, help="Canonical domain for SEO URLs")
    args = ap.parse_args()

    print("\n  THEOPHYSICS MEDIA — SEO BUILD")
    print("  " + "=" * 35)

    total = build_site(args.domain)

    if args.open:
        webbrowser.open(str(SITE_DIR / "index.html"))
        print("  Opened in browser.")

    if total == 0:
        print("\n  No images found. Drop images into folders and rebuild.")

    print()


if __name__ == "__main__":
    main()
