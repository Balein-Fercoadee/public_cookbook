#!/usr/bin/env python3
"""
Generate a static HTML cookbook from Obsidian recipe markdown files.

Usage:
    python generate_cookbook.py [--recipes-dir PATH] [--output-dir PATH]

Defaults:
    --recipes-dir  O:\\Stuff\\Recipes
    --output-dir   O:\\Stuff\\Recipes\\_public_cookbook\\site
"""

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------

def parse_frontmatter(text):
    """Extract YAML frontmatter and return (dict, remaining_text)."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("---", 3)
    if end == -1:
        return {}, text
    fm_str = text[3:end].strip()
    body = text[end + 3:].strip()
    fm = {}
    for line in fm_str.splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            val = val.strip()
            if val.startswith("[") and val.endswith("]"):
                fm[key.strip()] = [v.strip().strip("'\"") for v in val[1:-1].split(",")]
            else:
                fm[key.strip()] = val.strip("'\"")
    return fm, body


def extract_section(body, heading):
    """Extract content under a ## heading."""
    pattern = rf"^## {re.escape(heading)}\s*\n(.*?)(?=^## |\Z)"
    m = re.search(pattern, body, re.MULTILINE | re.DOTALL)
    return m.group(1).strip() if m else ""


def parse_ingredients(text):
    """Parse ingredient lines into list of strings."""
    items = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            items.append(line[2:])
        elif line.startswith("* "):
            items.append(line[2:])
    return items


def parse_directions(text):
    """Parse numbered direction steps."""
    steps = []
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"^\d+\.\s+(.*)", line)
        if m:
            steps.append(m.group(1))
    return steps


def parse_keywords(text):
    """Parse keyword bullet list."""
    kws = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("* "):
            kws.append(line[2:].strip())
    return kws


def inline_markdown(text):
    """Convert basic inline markdown to HTML."""
    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    # Escape HTML
    text = html.escape(text, quote=False)
    # Re-apply bold/italic after escaping
    text = re.sub(r"&lt;strong&gt;", "<strong>", text)
    text = re.sub(r"&lt;/strong&gt;", "</strong>", text)
    text = re.sub(r"&lt;em&gt;", "<em>", text)
    text = re.sub(r"&lt;/em&gt;", "</em>", text)
    return text


def slugify(name):
    """Create URL-friendly slug from recipe name."""
    slug = name.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[-\s]+", "-", slug)
    return slug.strip("-")


# ---------------------------------------------------------------------------
# Recipe data model
# ---------------------------------------------------------------------------

class Recipe:
    def __init__(self, path):
        self.path = path
        self.name = path.stem
        self.slug = slugify(self.name)
        self.tags = []
        self.ingredients = []
        self.directions = []
        self.keywords = []
        self.notes = ""
        self._parse()

    def _parse(self):
        text = self.path.read_text(encoding="utf-8")
        fm, body = parse_frontmatter(text)
        self.tags = fm.get("tags", [])

        # Extract title from first # heading
        m = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        if m:
            self.name = m.group(1).strip()
            self.slug = slugify(self.name)

        ing_text = extract_section(body, "Ingredients")
        self.ingredients = parse_ingredients(ing_text)

        dir_text = extract_section(body, "Directions")
        self.directions = parse_directions(dir_text)

        notes_text = extract_section(body, "Notes")
        self.notes = notes_text

        kw_text = extract_section(body, "Keywords")
        self.keywords = parse_keywords(kw_text)


# ---------------------------------------------------------------------------
# Category mapping (from Recipes.md index)
# ---------------------------------------------------------------------------

CATEGORY_MAP = {
    "Main Dishes": [],
    "Side Dishes": [],
    "Soups & Stews": [],
    "Stuffed Peppers": [],
    "Breads & Stuffing": [],
    "Sauces & Condiments": [],
    "Beans & Preserving": [],
    "Other": [],
}


def load_categories(recipes_dir):
    """Parse the Recipes.md index file to get category assignments."""
    index_path = recipes_dir / "Recipes.md"
    if not index_path.exists():
        return None

    text = index_path.read_text(encoding="utf-8")
    categories = {k: [] for k in CATEGORY_MAP}
    current_cat = None

    for line in text.splitlines():
        line = line.strip()
        # Check for ## heading
        m = re.match(r"^##\s+(.+)$", line)
        if m:
            cat_name = m.group(1).strip()
            if cat_name in categories:
                current_cat = cat_name
            else:
                current_cat = None
            continue

        # Check for wiki-link entries
        if current_cat and line.startswith("- [["):
            # Extract recipe name from [[...]] or [[path|name]]
            m = re.search(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", line)
            if m:
                recipe_name = m.group(1).strip()
                categories[current_cat].append(recipe_name)

    return categories


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------

CSS = """\
:root {
  --bg: #fafaf8;
  --text: #2c2c2c;
  --accent: #c0392b;
  --accent-light: #e74c3c;
  --border: #ddd;
  --card-bg: #fff;
  --tag-bg: #f0ede8;
  --tag-text: #5a4e3c;
  --max-width: 900px;
}

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
  font-family: 'Georgia', 'Times New Roman', serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.7;
  max-width: var(--max-width);
  margin: 0 auto;
  padding: 1rem;
}

a { color: var(--accent); text-decoration: none; }
a:hover { color: var(--accent-light); text-decoration: underline; }

header {
  text-align: center;
  padding: 2rem 0 1rem;
  border-bottom: 2px solid var(--accent);
  margin-bottom: 2rem;
}

header h1 {
  font-size: 2.5rem;
  font-weight: normal;
  letter-spacing: 0.05em;
  color: var(--accent);
}

header p { color: #666; margin-top: 0.5rem; }

.search-box {
  width: 100%;
  padding: 0.75rem 1rem;
  font-size: 1rem;
  border: 1px solid var(--border);
  border-radius: 4px;
  margin-bottom: 1.5rem;
  font-family: inherit;
}

.tag-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1.5rem;
}

.tag-btn {
  padding: 0.3rem 0.8rem;
  background: var(--tag-bg);
  color: var(--tag-text);
  border: 1px solid var(--border);
  border-radius: 20px;
  cursor: pointer;
  font-size: 0.85rem;
  font-family: inherit;
  transition: all 0.2s;
}

.tag-btn:hover, .tag-btn.active {
  background: var(--accent);
  color: white;
  border-color: var(--accent);
}

.category-section {
  margin-bottom: 2.5rem;
}

.category-section h2 {
  font-size: 1.5rem;
  font-weight: normal;
  color: var(--accent);
  border-bottom: 1px solid var(--border);
  padding-bottom: 0.5rem;
  margin-bottom: 1rem;
}

.recipe-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 1rem;
}

.recipe-card {
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 1rem;
  transition: box-shadow 0.2s;
}

.recipe-card:hover {
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

.recipe-card h3 {
  font-size: 1.1rem;
  font-weight: normal;
  margin-bottom: 0.5rem;
}

.recipe-card h3 a { color: var(--text); }
.recipe-card h3 a:hover { color: var(--accent); }

.recipe-card .keywords {
  font-size: 0.8rem;
  color: #888;
}

/* Recipe detail page */
.recipe-detail {
  max-width: 700px;
  margin: 0 auto;
}

.recipe-detail h1 {
  font-size: 2rem;
  font-weight: normal;
  color: var(--accent);
  margin-bottom: 1.5rem;
}

.recipe-detail h2 {
  font-size: 1.3rem;
  font-weight: normal;
  color: var(--accent);
  margin: 1.5rem 0 0.75rem;
  border-bottom: 1px solid var(--border);
  padding-bottom: 0.25rem;
}

.recipe-detail ul {
  list-style: none;
  padding: 0;
}

.recipe-detail ul li {
  padding: 0.3rem 0;
  border-bottom: 1px dotted #eee;
}

.recipe-detail ol {
  padding-left: 1.5rem;
}

.recipe-detail ol li {
  padding: 0.5rem 0;
}

.recipe-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin: 1rem 0;
}

.recipe-tag {
  padding: 0.2rem 0.6rem;
  background: var(--tag-bg);
  color: var(--tag-text);
  border-radius: 12px;
  font-size: 0.8rem;
}

.back-link {
  display: inline-block;
  margin-bottom: 1.5rem;
  font-size: 0.9rem;
}

.notes-section {
  background: #fdf6e3;
  border-left: 3px solid #f39c12;
  padding: 1rem;
  margin: 1.5rem 0;
  font-style: italic;
}

footer {
  text-align: center;
  padding: 2rem 0;
  color: #999;
  font-size: 0.85rem;
  border-top: 1px solid var(--border);
  margin-top: 3rem;
}

.no-results {
  text-align: center;
  color: #999;
  padding: 2rem;
  font-style: italic;
}

.print-button {
  position: fixed;
  bottom: 2rem;
  right: 2rem;
  padding: 0.75rem 1.5rem;
  background: var(--accent);
  color: white;
  border: none;
  border-radius: 50px;
  cursor: pointer;
  font-size: 1rem;
  font-family: inherit;
  box-shadow: 0 4px 12px rgba(0,0,0,0.15);
  transition: all 0.2s;
  z-index: 1000;
}

.print-button:hover {
  background: var(--accent-light);
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(0,0,0,0.2);
}

@media print {
  header, .search-box, .tag-filters, .back-link, footer, .print-button { display: none; }
  body { max-width: 100%; font-size: 12pt; }
  .recipe-detail { max-width: 100%; }
  .recipe-detail h1 { page-break-after: avoid; }
  .recipe-detail h2 { page-break-after: avoid; }
  .recipe-detail ul, .recipe-detail ol { page-break-inside: avoid; }
}

@media (max-width: 600px) {
  header h1 { font-size: 1.8rem; }
  .recipe-grid { grid-template-columns: 1fr; }
  .print-button { bottom: 1rem; right: 1rem; padding: 0.6rem 1.2rem; font-size: 0.9rem; }
}
"""

SEARCH_JS = """\
(function() {
  const searchInput = document.getElementById('search');
  const cards = document.querySelectorAll('.recipe-card');
  const tagBtns = document.querySelectorAll('.tag-btn');
  let activeTag = null;

  // Clear search on page load to prevent retaining previous entries
  window.addEventListener('load', () => {
    searchInput.value = '';
  });

  function filter() {
    const query = (searchInput.value || '').toLowerCase();
    let visibleCount = 0;

    cards.forEach(card => {
      const text = card.textContent.toLowerCase();
      const tags = (card.dataset.tags || '').toLowerCase();
      const matchesSearch = !query || text.includes(query);
      const matchesTag = !activeTag || tags.includes(activeTag.toLowerCase());
      const show = matchesSearch && matchesTag;
      card.style.display = show ? '' : 'none';
      if (show) visibleCount++;
    });

    // Hide empty categories
    document.querySelectorAll('.category-section').forEach(section => {
      const visible = section.querySelectorAll('.recipe-card:not([style*="display: none"])').length;
      section.style.display = visible > 0 ? '' : 'none';
    });

    // No results message
    let noRes = document.getElementById('no-results');
    if (!noRes) {
      noRes = document.createElement('p');
      noRes.id = 'no-results';
      noRes.className = 'no-results';
      noRes.textContent = 'No recipes match your search.';
      document.querySelector('main').appendChild(noRes);
    }
    noRes.style.display = visibleCount === 0 ? '' : 'none';
  }

  searchInput.addEventListener('input', filter);

  tagBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const tag = btn.dataset.tag;
      if (activeTag === tag) {
        activeTag = null;
        btn.classList.remove('active');
      } else {
        tagBtns.forEach(b => b.classList.remove('active'));
        activeTag = tag;
        btn.classList.add('active');
      }
      filter();
    });
  });
})();
"""


def render_recipe_page(recipe, categories=None):
    """Render a single recipe detail page."""
    ingredients_html = "\n".join(f"      <li>{inline_markdown(i)}</li>" for i in recipe.ingredients)
    directions_html = "\n".join(f"      <li>{inline_markdown(d)}</li>" for d in recipe.directions)
    tags_html = "\n".join(f'      <span class="recipe-tag">{html.escape(t)}</span>' for t in recipe.tags if t != "recipes")
    keywords_html = ", ".join(html.escape(k) for k in recipe.keywords)

    notes_html = ""
    if recipe.notes:
        notes_html = f'\n    <div class="notes-section">{inline_markdown(recipe.notes)}</div>'

    # Schema.org structured data
    schema = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": recipe.name,
        "recipeIngredient": recipe.ingredients,
        "recipeInstructions": [
            {"@type": "HowToStep", "text": d} for d in recipe.directions
        ],
        "keywords": ", ".join(recipe.keywords),
    }
    schema_json = json.dumps(schema, ensure_ascii=False)

    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(recipe.name)} — Cookbook</title>
  <link rel="stylesheet" href="../css/style.css">
  <script type="application/ld+json">{schema_json}</script>
</head>
<body>
  <div class="recipe-detail">
    <a href="../index.html" class="back-link">&larr; Back to all recipes</a>
    <h1>{html.escape(recipe.name)}</h1>

    <div class="recipe-tags">
{tags_html}
    </div>

    <h2>Ingredients</h2>
    <ul>
{ingredients_html}
    </ul>

    <h2>Directions</h2>
    <ol>
{directions_html}
    </ol>
{notes_html}

    {"<p><strong>Keywords:</strong> " + keywords_html + "</p>" if keywords_html else ""}
  </div>

  <footer>
    <p>Made with &#10084; from a personal recipe collection</p>
  </footer>
</body>
</html>
"""


def render_index_page(recipes, categories):
    """Render the main index page."""
    from datetime import datetime
    last_updated = datetime.now().strftime("%B %d, %Y")

    # Collect all unique keywords for tag filters
    all_keywords = set()
    for r in recipes:
        all_keywords.update(r.keywords)
    all_keywords = sorted(all_keywords)

    tag_buttons = "\n".join(
        f'    <button class="tag-btn" data-tag="{html.escape(kw)}">{html.escape(kw)}</button>'
        for kw in all_keywords
    )

    # Build category sections
    category_sections = []
    for cat_name, recipe_names in categories.items():
        if not recipe_names:
            continue
        cards = []
        for name in recipe_names:
            # Find matching recipe
            match = next((r for r in recipes if r.name == name), None)
            if not match:
                continue
            kw_str = ", ".join(match.keywords)
            tags_str = " ".join(match.tags)
            cards.append(f"""\
    <div class="recipe-card" data-tags="{html.escape(tags_str)}">
      <h3><a href="recipes/{match.slug}.html">{html.escape(match.name)}</a></h3>
      <div class="keywords">{html.escape(kw_str)}</div>
    </div>""")

        if cards:
            cards_html = "\n".join(cards)
            category_sections.append(f"""\
  <section class="category-section">
    <h2>{html.escape(cat_name)}</h2>
    <div class="recipe-grid">
{cards_html}
    </div>
  </section>""")

    sections_html = "\n".join(category_sections)

    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Cookbook</title>
  <link rel="stylesheet" href="css/style.css">
</head>
<body>
  <header>
    <h1>Cookbook</h1>
    <p>A collection of favorite recipes</p>
  </header>

  <main>
    <input type="text" id="search" class="search-box" placeholder="Search recipes by name, ingredient, or keyword..." autocomplete="off">

    <div class="tag-filters">
{tag_buttons}
    </div>

{sections_html}
  </main>

  <footer>
    <p>Made with &#10084; from a personal recipe collection</p>
    <p>Last updated: {last_updated}</p>
  </footer>

  <button class="print-button" onclick="window.print()">🖨️ Print</button>

  <script src="js/search.js"></script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate static HTML cookbook from recipe markdown files")
    parser.add_argument("--recipes-dir", default=r"O:\Stuff\Recipes", help="Directory containing recipe .md files")
    parser.add_argument("--output-dir", default=r"O:\Stuff\Recipes\_public_cookbook\site", help="Output directory for generated site")
    args = parser.parse_args()

    recipes_dir = Path(args.recipes_dir)
    output_dir = Path(args.output_dir)

    if not recipes_dir.exists():
        print(f"Error: recipes directory not found: {recipes_dir}", file=sys.stderr)
        sys.exit(1)

    # Load all recipes
    recipe_files = sorted(recipes_dir.glob("*.md"))
    recipes = []
    for f in recipe_files:
        if f.name.lower() in ("recipes.md", "scaling guide.md"):
            continue
        try:
            recipes.append(Recipe(f))
        except Exception as e:
            print(f"Warning: failed to parse {f.name}: {e}", file=sys.stderr)

    print(f"Parsed {len(recipes)} recipes")

    # Load categories from index
    categories = load_categories(recipes_dir)
    if categories is None:
        print("Warning: could not find Recipes.md index, using flat layout", file=sys.stderr)
        categories = {"All Recipes": [r.name for r in recipes]}
    else:
        # Report uncategorized recipes
        categorized = set()
        for names in categories.values():
            categorized.update(names)
        uncategorized = [r.name for r in recipes if r.name not in categorized]
        if uncategorized:
            print(f"Note: {len(uncategorized)} recipes not in any category: {', '.join(uncategorized[:5])}{'...' if len(uncategorized) > 5 else ''}")

    # Create output directories
    (output_dir / "recipes").mkdir(parents=True, exist_ok=True)
    (output_dir / "css").mkdir(parents=True, exist_ok=True)
    (output_dir / "js").mkdir(parents=True, exist_ok=True)

    # Write CSS and JS
    (output_dir / "css" / "style.css").write_text(CSS, encoding="utf-8")
    (output_dir / "js" / "search.js").write_text(SEARCH_JS, encoding="utf-8")

    # Write recipe pages
    for recipe in recipes:
        page = render_recipe_page(recipe)
        (output_dir / "recipes" / f"{recipe.slug}.html").write_text(page, encoding="utf-8")

    # Write index page
    index_page = render_index_page(recipes, categories)
    (output_dir / "index.html").write_text(index_page, encoding="utf-8")

    print(f"Generated site at: {output_dir}")
    print(f"  - {len(recipes)} recipe pages")
    print(f"  - index.html with search and filtering")
    print(f"  - css/style.css, js/search.js")


if __name__ == "__main__":
    main()