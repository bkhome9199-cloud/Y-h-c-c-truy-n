#!/usr/bin/env python3
"""
Tự động tạo tệp sitemap.xml dựa trên các bài viết đã đến thời điểm xuất bản (publishDate <= hiện tại) trong articles.json.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

DEFAULT_SITE_URL = "https://xn--yhct-tcs-qcb.vn/"


def parse_iso_datetime(value: str) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def generate_sitemap(
    articles_path: Path,
    output_path: Path,
    base_url: str,
    now_utc: datetime | None = None,
) -> tuple[int, int]:
    now = now_utc or datetime.now(timezone.utc)
    clean_base = base_url.rstrip("/") + "/"

    raw_data = json.loads(articles_path.read_text(encoding="utf-8"))
    items = raw_data if isinstance(raw_data, list) else raw_data.get("articles", [])

    published: list[tuple[str, datetime]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        article_id = str(item.get("id", "")).strip()
        pub_dt = parse_iso_datetime(str(item.get("publishDate", "")))
        if not article_id or pub_dt is None:
            continue
        if pub_dt <= now:
            published.append((article_id, pub_dt))

    latest_dt = max((dt for _, dt in published), default=now)

    url_entries = [
        f"""  <url>
    <loc>{escape(clean_base)}</loc>
    <lastmod>{latest_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>"""
    ]

    for article_id, pub_dt in published:
        article_url = f"{clean_base}bai-viet/{article_id}/"
        url_entries.append(
            f"""  <url>
    <loc>{escape(article_url)}</loc>
    <lastmod>{pub_dt.strftime('%Y-%m-%dT%H:%M:%SZ')}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.9</priority>
  </url>"""
        )

    xml_content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(url_entries)
        + "\n</urlset>\n"
    )
    output_path.write_text(xml_content, encoding="utf-8")
    return len(published), len(items)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate sitemap.xml and per-article SEO pages from articles.json")
    parser.add_argument("--articles", default="articles.json", help="Path to articles.json")
    parser.add_argument("--output", default="sitemap.xml", help="Output path for sitemap.xml")
    parser.add_argument("--base-url", default=DEFAULT_SITE_URL, help="Canonical base URL of the website")
    parser.add_argument("--no-pages", action="store_true", help="Skip generating bai-viet/<id>/index.html pages")
    args = parser.parse_args()

    articles_path = Path(args.articles)
    output_path = Path(args.output)
    pub_count, total_count = generate_sitemap(
        articles_path,
        output_path,
        args.base_url,
    )
    print(f"Generated {args.output}: {pub_count}/{total_count} published articles included.")

    if not args.no_pages:
        import importlib.util

        seo_script = Path(__file__).resolve().parent / "generate-seo-pages.py"
        spec = importlib.util.spec_from_file_location("generate_seo_pages", seo_script)
        if spec and spec.loader:
            seo_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(seo_mod)
            seo_dir = output_path.parent / "bai-viet"
            pages_count, _ = seo_mod.generate_seo_pages(articles_path, seo_dir, args.base_url)
            print(f"Generated {pages_count}/{total_count} SEO article pages in {seo_dir}/.")


if __name__ == "__main__":
    main()
