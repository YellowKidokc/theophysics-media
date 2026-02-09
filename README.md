# Theophysics Media

Visual gallery for the Theophysics framework. Doubles as an Obsidian vault and a Cloudflare Pages website.

## Folders

| Folder | Purpose |
|--------|---------|
| `_featured/` | Top-of-page showcase (key images) |
| `Charts/` | Data charts and analysis plots |
| `Diagrams/` | Physics and system diagrams |
| `Equations/` | Master equation SVGs and formula visuals |
| `Misc/` | Uncategorized |
| `Papers/` | Paper figures and illustrations |
| `Social/` | TikTok, Substack, social media images |
| `Theology/` | Trinity, theological framework visuals |

## How to Deploy

1. Drop images into any folder (add a `.md` sidecar for SEO metadata)
2. Double-click **deploy.bat**
3. Git pushes to GitHub → Cloudflare auto-deploys

## SEO

Every image has a YAML sidecar `.md` file with:
- `title`, `alt_text`, `description`, `keywords`
- Schema.org `ImageObject` structured data on each page
- Open Graph + Twitter Card meta tags
- `sitemap.xml` with image entries for Google

## Architecture

```
You drop images here (Obsidian vault)
        |
   deploy.bat  →  git push  →  GitHub
        |                         |
   build.py runs on CF     Cloudflare Pages
        |                    auto-deploys
   _site/ generated           site live
```

## Internal

| File | Purpose |
|------|---------|
| `build.py` | Generates `_site/` with gallery + individual pages + sitemap |
| `deploy.bat` | One-click: git add + commit + push |
| `_tools/sort_images.py` | Bulk import images from v3 vault |
| `_tools/seo_upgrade.py` | Add SEO fields to existing sidecars |
