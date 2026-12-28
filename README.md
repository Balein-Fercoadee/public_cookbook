# Cookbook

A static HTML cookbook generated from a personal recipe collection.

## What this is

This repository contains a self-contained static website that displays recipes in a clean, searchable format. The site is generated from markdown recipe files using a Python script and can be hosted on GitHub Pages or any static file host.

## Features

- **Search** — filter recipes by name, ingredient, or keyword in real-time
- **Category browsing** — organized by dish type (Main Dishes, Sauces, Soups, etc.)
- **Tag filtering** — click tags like "Vegetarian", "Serbian", "Sauce" to filter
- **Print-friendly** — each recipe prints cleanly without navigation clutter
- **Responsive** — works on phone, tablet, and desktop
- **SEO-ready** — includes schema.org Recipe markup for rich snippets

## Structure

```
site/
├── index.html          # Homepage with search and category listings
├── recipes/            # Individual recipe pages (one HTML per recipe)
├── css/style.css       # Styling
└── js/search.js        # Search and filter functionality
```

## Usage

### Viewing locally

Open `site/index.html` in any web browser.

### Regenerating the site

The site is generated from markdown recipe files using `generate_cookbook.py`. To regenerate:

```bash
python generate_cookbook.py --recipes-dir /path/to/recipes --output-dir ./site
```

The generator expects markdown files with:
- YAML frontmatter with `tags` field
- `## Ingredients` section with bullet-listed ingredients
- `## Directions` section with numbered steps
- Optional `## Notes` and `## Keywords` sections

### Hosting

This site can be hosted on:
- **GitHub Pages** (free, easiest) — push this repo and enable Pages in settings
- **Netlify** or **Cloudflare Pages** — connect the repo for automatic deployments
- **Any static host** — upload the `site/` folder contents

## License

Personal project — recipes are shared for family and friends.