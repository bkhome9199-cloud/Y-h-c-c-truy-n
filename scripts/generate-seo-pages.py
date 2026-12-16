#!/usr/bin/env python3
"""
Tạo các trang HTML tĩnh chuẩn SEO, Open Graph (Facebook/Zalo) và JSON-LD cho từng bài viết
đã đến thời điểm xuất bản (publishDate <= hiện tại) tại thư mục bai-viet/<id>/index.html.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_SITE_URL = "https://xn--yhct-tcs-qcb.vn/"
DEFAULT_FALLBACK_IMAGE = "ysy-nguyen-hai-bang.jpg"


def parse_iso_datetime(value: str) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_vi_date(value: str) -> str:
    parsed = parse_iso_datetime(value)
    if parsed is None:
        return ""
    return parsed.astimezone(timezone(datetime.now().astimezone().utcoffset() or timezone.utc.utcoffset(None))).strftime("%d/%m/%Y")


def format_vi_date_vn(value: str) -> str:
    if not value:
        return ""
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt_obj = datetime.fromisoformat(normalized)
        return dt_obj.strftime("%d/%m/%Y")
    except ValueError:
        return ""


def normalize_token(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def get_article_gallery(art: dict) -> list[dict]:
    raw_gallery = art.get("gallery")
    if isinstance(raw_gallery, list) and len(raw_gallery) > 0:
        items = []
        for entry in raw_gallery:
            if not isinstance(entry, dict) or not entry.get("src"):
                continue
            items.append(
                {
                    "src": str(entry["src"]).lstrip("/"),
                    "alt": str(entry.get("alt") or art.get("imageAlt") or art.get("title") or ""),
                    "caption": str(entry.get("caption") or entry.get("alt") or art.get("imageAlt") or art.get("title") or ""),
                    "contain": bool(entry.get("contain", False)),
                }
            )
        if items:
            return items
    if art.get("image"):
        return [
            {
                "src": str(art["image"]).lstrip("/"),
                "alt": str(art.get("imageAlt") or art.get("title") or ""),
                "caption": str(art.get("imageAlt") or art.get("title") or ""),
                "contain": bool(art.get("imageContain", False)),
            }
        ]
    return []


def get_related_articles(current_art: dict, published: list[dict], limit: int = 3) -> list[tuple[dict, str]]:
    current_id = current_art.get("id")
    current_tags = {normalize_token(t) for t in (current_art.get("tags") or []) if t}
    candidates: list[tuple[int, dict, str]] = []

    for item in published:
        if item.get("id") == current_id:
            continue
        score = 0
        reason = "Chuyên đề cùng hệ thống YHCT"
        if item.get("subTopic") and current_art.get("subTopic") and item["subTopic"] == current_art["subTopic"]:
            score += 100
            reason = f"Cùng nhóm: {item['subTopic']}"
        elif item.get("topic") == current_art.get("topic"):
            score += 55
            reason = f"Cùng chủ đề: {item['topic']}"

        overlap = sum(1 for t in (item.get("tags") or []) if normalize_token(t) in current_tags)
        score += overlap * 15
        if score < 55 and overlap > 0:
            reason = f"Liên quan: {item.get('subTopic') or item.get('topic')}"
        candidates.append((score, item, reason))

    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return [(item, reason) for _, item, reason in candidates[:limit]]


def build_body_html(paragraphs: list[str], gallery: list[dict]) -> str:
    inline_slots: dict[int, int] = {}
    if len(gallery) >= 2 and len(paragraphs) >= 3:
        inline_slots[1] = 1
    if len(gallery) >= 3 and len(paragraphs) >= 5:
        inline_slots[3] = 2
    elif len(gallery) >= 4 and len(paragraphs) >= 4:
        inline_slots[2] = 2
    if len(gallery) >= 5 and len(paragraphs) >= 6:
        inline_slots[4] = 3

    parts: list[str] = []
    for idx, paragraph in enumerate(paragraphs):
        parts.append(f"<p>{paragraph}</p>")
        if idx in inline_slots:
            g_idx = inline_slots[idx]
            g = gallery[g_idx]
            bg_cls = "bg-white p-2" if g["contain"] else "bg-jade-950"
            obj_cls = "object-contain" if g["contain"] else "object-cover"
            parts.append(
                f"""
                <figure class="my-6 rounded-2xl overflow-hidden border border-gold-600/25 bg-silk-100/90 shadow-sm cursor-pointer group" data-open-lightbox="{g_idx}">
                    <div class="relative overflow-hidden {bg_cls}">
                        <img src="../../{html.escape(g['src'], quote=True)}" alt="{html.escape(g['alt'], quote=True)}" loading="lazy" class="w-full max-h-96 {obj_cls} group-hover:scale-[1.02] transition-transform duration-300">
                        <span class="absolute bottom-2.5 right-2.5 px-2.5 py-1 rounded-full bg-jade-950/80 text-silk-50 text-[11px] font-semibold backdrop-blur-sm">🔍 Nhấn phóng to ({g_idx + 1}/{len(gallery)})</span>
                    </div>
                    <figcaption class="px-4 py-2.5 text-xs text-ink-700 italic leading-relaxed border-t border-gold-600/15">
                        {html.escape(g['caption'] or g['alt'])}
                    </figcaption>
                </figure>
                """.strip()
            )
    return "\n".join(parts)


def render_article_page(art: dict, published: list[dict], base_url: str) -> str:
    clean_base = base_url.rstrip("/") + "/"
    article_id = str(art["id"]).strip()
    article_url = f"{clean_base}bai-viet/{article_id}/"

    title = str(art.get("title") or "")
    summary = str(art.get("summary") or "")
    category = str(art.get("category") or art.get("topic") or "Chuyên đề YHCT")
    topic = str(art.get("topic") or "Tác động cột sống")
    sub_topic = str(art.get("subTopic") or topic)
    author = str(art.get("author") or "Y sỹ YHCT Bằng DY")
    read_time = str(art.get("readingTime") or "5 phút đọc")
    publish_iso = str(art.get("publishDate") or "")
    date_vi = format_vi_date_vn(publish_iso)
    citation = str(art.get("citation") or "")
    tags = [str(t) for t in (art.get("tags") or []) if t]
    paragraphs = [str(p) for p in (art.get("paragraphs") or [])]

    gallery = get_article_gallery(art)
    og_rel = gallery[0]["src"] if gallery else (str(art.get("image") or DEFAULT_FALLBACK_IMAGE).lstrip("/"))
    og_image_url = f"{clean_base}{og_rel}"
    og_image_alt = gallery[0]["alt"] if gallery else str(art.get("imageAlt") or title)

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "@id": f"{article_url}#article",
                "mainEntityOfPage": {"@type": "WebPage", "@id": article_url},
                "headline": title,
                "description": summary,
                "image": [f"{clean_base}{g['src']}" for g in gallery] if gallery else [og_image_url],
                "datePublished": publish_iso,
                "dateModified": publish_iso,
                "inLanguage": "vi-VN",
                "articleSection": topic,
                "keywords": ", ".join(tags),
                "author": {
                    "@type": "Person",
                    "name": author,
                    "jobTitle": "Y sỹ Y học cổ truyền",
                },
                "publisher": {
                    "@type": "Organization",
                    "name": "Mộc Tâm - Dưỡng Cốt Nhuận Bì",
                    "url": clean_base,
                    "logo": {
                        "@type": "ImageObject",
                        "url": f"{clean_base}{DEFAULT_FALLBACK_IMAGE}",
                    },
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Trang chủ", "item": clean_base},
                    {"@type": "ListItem", "position": 2, "name": topic, "item": f"{clean_base}#thu-vien-kien-thuc"},
                    {"@type": "ListItem", "position": 3, "name": title, "item": article_url},
                ],
            },
        ],
    }

    gallery_json = json.dumps(
        [
            {
                "src": f"../../{g['src']}",
                "alt": g["alt"],
                "caption": g["caption"],
                "contain": g["contain"],
            }
            for g in gallery
        ],
        ensure_ascii=False,
    )

    body_html = build_body_html(paragraphs, gallery)
    related = get_related_articles(art, published, 3)

    if gallery:
        first_g = gallery[0]
        first_cls = (
            "w-full max-h-[28rem] object-contain bg-white p-2 cursor-zoom-in"
            if first_g["contain"]
            else "w-full max-h-[28rem] object-cover object-center cursor-zoom-in"
        )
        multi_hidden = "" if len(gallery) > 1 else " hidden"
        thumbs_html = ""
        if len(gallery) > 1:
            thumb_btns = "\n".join(
                f"""<button type="button" data-thumb-idx="{i}" class="relative shrink-0 rounded-xl overflow-hidden border-2 transition-all {'border-jade-900 ring-2 ring-gold-500/40' if i == 0 else 'border-transparent opacity-75 hover:opacity-100'}" title="{html.escape(g['caption'] or g['alt'], quote=True)}">
                    <img src="../../{html.escape(g['src'], quote=True)}" alt="{html.escape(g['alt'], quote=True)}" class="w-16 h-12 sm:w-20 sm:h-14 object-cover">
                </button>"""
                for i, g in enumerate(gallery)
            )
            thumbs_html = f'<div id="page-gallery-thumbs" class="px-3 py-2.5 bg-silk-50 border-t border-gold-600/15 flex items-center gap-2 overflow-x-auto">{thumb_btns}</div>'

        hero_block = f"""
        <div class="rounded-2xl overflow-hidden border border-gold-600/25 bg-silk-100">
            <div class="relative bg-jade-950/95">
                <img id="page-hero-img" src="../../{html.escape(first_g['src'], quote=True)}" alt="{html.escape(first_g['alt'], quote=True)}" class="{first_cls}">
                <span id="page-hero-counter" class="absolute top-3 right-3 px-2.5 py-1 rounded-full bg-jade-950/80 text-gold-300 text-xs font-semibold border border-gold-500/30{multi_hidden}">Ảnh 1 / {len(gallery)}</span>
                <button type="button" id="page-gallery-prev" aria-label="Ảnh trước" class="absolute left-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-jade-950/75 hover:bg-jade-900 text-silk-50 border border-gold-500/40 flex items-center justify-center font-bold shadow-lg{multi_hidden}">‹</button>
                <button type="button" id="page-gallery-next" aria-label="Ảnh tiếp theo" class="absolute right-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-jade-950/75 hover:bg-jade-900 text-silk-50 border border-gold-500/40 flex items-center justify-center font-bold shadow-lg{multi_hidden}">›</button>
            </div>
            <div class="px-4 py-2.5 bg-silk-100 border-t border-gold-600/20 flex items-center justify-between gap-3">
                <p id="page-hero-caption" class="text-xs text-ink-700 italic leading-relaxed">{html.escape(first_g['caption'] or first_g['alt'])}</p>
                <button type="button" id="page-zoom-btn" class="shrink-0 text-[11px] font-bold text-jade-900 hover:text-cinnabar-700 whitespace-nowrap">Phóng to ⤢</button>
            </div>
            {thumbs_html}
        </div>
        """
    else:
        hero_block = ""

    tags_html = "\n".join(
        f'<a href="../../#thu-vien-kien-thuc" class="px-3 py-1 rounded-full bg-silk-200/80 hover:bg-jade-100 text-ink-700 hover:text-jade-900 text-xs font-medium transition-colors">#{html.escape(t)}</a>'
        for t in tags
    )

    related_html = "\n".join(
        f"""<a href="../{html.escape(rel['id'], quote=True)}/" class="text-left group bg-silk-100/90 hover:bg-jade-50 rounded-2xl border border-gold-600/25 hover:border-jade-900/40 p-4 flex flex-col justify-between gap-3 transition-all shadow-sm hover:shadow-md">
            <div class="space-y-2">
                <span class="inline-block px-2.5 py-0.5 rounded-full bg-gold-100 text-gold-700 text-[10px] font-bold">{html.escape(reason)}</span>
                <h3 class="font-serif text-lg font-bold text-jade-900 group-hover:text-cinnabar-700 leading-snug transition-colors">{html.escape(str(rel.get('title') or ''))}</h3>
                <p class="text-xs text-ink-700 line-clamp-2 leading-relaxed">{html.escape(str(rel.get('summary') or ''))}</p>
            </div>
            <span class="inline-flex items-center gap-1.5 text-xs font-bold text-jade-900 group-hover:text-cinnabar-700 pt-2 border-t border-gold-600/15">
                <span>Xem bài viết</span><span>→</span>
            </span>
        </a>"""
        for rel, reason in related
    )

    return f"""<!DOCTYPE html>
<html lang="vi" class="scroll-smooth">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html.escape(title)} | Mộc Tâm - Dưỡng Cốt Nhuận Bì</title>
    <meta name="description" content="{html.escape(summary, quote=True)}">
    <link rel="canonical" href="{html.escape(article_url, quote=True)}">

    <!-- Open Graph & Social Sharing Metadata -->
    <meta property="og:type" content="article">
    <meta property="og:locale" content="vi_VN">
    <meta property="og:site_name" content="Mộc Tâm - Dưỡng Cốt Nhuận Bì">
    <meta property="og:url" content="{html.escape(article_url, quote=True)}">
    <meta property="og:title" content="{html.escape(title, quote=True)}">
    <meta property="og:description" content="{html.escape(summary, quote=True)}">
    <meta property="og:image" content="{html.escape(og_image_url, quote=True)}">
    <meta property="og:image:alt" content="{html.escape(og_image_alt, quote=True)}">
    <meta property="article:published_time" content="{html.escape(publish_iso, quote=True)}">
    <meta property="article:author" content="{html.escape(author, quote=True)}">
    <meta property="article:section" content="{html.escape(topic, quote=True)}">

    <!-- Twitter / X Card -->
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{html.escape(title, quote=True)}">
    <meta name="twitter:description" content="{html.escape(summary, quote=True)}">
    <meta name="twitter:image" content="{html.escape(og_image_url, quote=True)}">

    <script type="application/ld+json">
{json.dumps(json_ld, ensure_ascii=False, indent=4)}
    </script>

    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,300;0,400;0,500;0,600;0,700;1,400&family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,500;1,600&display=swap" rel="stylesheet">
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        tailwind.config = {{
            theme: {{
                extend: {{
                    colors: {{
                        jade: {{ 950: '#0A2118', 900: '#1B4332', 800: '#24553F', 700: '#2D6A4F', 600: '#40916C', 100: '#E6F1EC', 50: '#F2F8F5' }},
                        gold: {{ 700: '#9A7418', 600: '#C59B27', 500: '#D4AF37', 400: '#E3C565', 300: '#EDD88E', 100: '#FBF5E4', 50: '#FDFBF2' }},
                        cinnabar: {{ 800: '#78191C', 700: '#9B2226', 100: '#FBEAEA' }},
                        silk: {{ 50: '#FDFCFA', 100: '#FAF8F3', 200: '#F2EDE1', 300: '#E5DEC9' }},
                        ink: {{ 900: '#1A201D', 700: '#37403B', 500: '#5F6B64' }}
                    }},
                    fontFamily: {{
                        serif: ['"Cormorant Garamond"', 'Georgia', 'serif'],
                        sans: ['"Be Vietnam Pro"', 'system-ui', 'sans-serif']
                    }}
                }}
            }}
        }}
    </script>
</head>
<body class="bg-silk-100 text-ink-900 font-sans antialiased selection:bg-jade-900 selection:text-silk-100 pb-20 md:pb-8">
    <header class="sticky top-0 z-40 bg-silk-100/95 backdrop-blur-md border-b border-gold-600/25 shadow-sm">
        <div class="max-w-5xl mx-auto px-4 sm:px-6 py-3 flex items-center justify-between gap-3">
            <a href="../../" class="flex items-center gap-2.5 group min-w-0">
                <span class="px-3 py-1.5 rounded-full bg-jade-900 text-silk-50 text-xs font-semibold shrink-0 group-hover:bg-jade-800 transition-colors">← Trang chủ</span>
                <div class="min-w-0">
                    <span class="block font-serif font-bold text-sm sm:text-base text-jade-900 truncate">MỘC TÂM - DƯỠNG CỐT NHUẬN BÌ</span>
                    <span class="block text-[10px] sm:text-[11px] text-gold-700 font-semibold truncate">Y sỹ YHCT Bằng DY • Phúc Thịnh, Hà Nội</span>
                </div>
            </a>
            <div class="flex items-center gap-2 shrink-0">
                <a href="../../#danh-gia-trieu-chung" class="hidden sm:inline-flex px-3.5 py-2 rounded-full bg-silk-50 hover:bg-jade-50 text-jade-900 border border-jade-900/20 text-xs font-semibold transition-colors">Tự đánh giá</a>
                <a href="https://zalo.me/0898765865" target="_blank" rel="noopener noreferrer" class="inline-flex px-3.5 py-2 rounded-full bg-jade-900 hover:bg-jade-800 text-silk-50 text-xs font-semibold border border-gold-500/40 transition-colors">Nhắn Zalo</a>
            </div>
        </div>
    </header>

    <main class="max-w-4xl mx-auto px-4 sm:px-6 py-6 sm:py-10">
        <nav aria-label="Breadcrumb" class="flex flex-wrap items-center gap-2 text-xs text-ink-500 mb-5">
            <a href="../../" class="hover:text-jade-900 font-medium">Trang chủ</a>
            <span>›</span>
            <a href="../../#thu-vien-kien-thuc" class="hover:text-jade-900 font-medium">{html.escape(topic)}</a>
            <span>›</span>
            <span class="text-jade-900 font-semibold truncate max-w-xs sm:max-w-md">{html.escape(sub_topic)}</span>
        </nav>

        <article class="bg-silk-50 rounded-3xl border border-gold-600/30 shadow-lg p-5 sm:p-8 lg:p-10 space-y-6">
            <header class="space-y-3 border-b border-gold-600/20 pb-5">
                <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="flex flex-wrap items-center gap-2">
                        <span class="inline-block px-3 py-1 rounded-full bg-jade-100 text-jade-900 text-xs font-bold">{html.escape(category)}</span>
                        <span class="inline-block px-2.5 py-1 rounded-full bg-gold-100 text-gold-700 text-xs font-semibold">{html.escape(sub_topic)}</span>
                    </div>
                    <button type="button" id="copy-share-btn" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-silk-200 hover:bg-jade-100 text-jade-900 text-xs font-semibold transition-colors">
                        <span id="copy-share-label">Sao chép link chia sẻ</span>
                    </button>
                </div>
                <h1 class="font-serif text-2xl sm:text-4xl font-bold text-jade-900 leading-snug">{html.escape(title)}</h1>
                <div class="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs sm:text-sm text-ink-500">
                    <span>Tác giả: <strong class="text-jade-900">{html.escape(author)}</strong></span>
                    <span>•</span>
                    <span>Đăng ngày {html.escape(date_vi)}</span>
                    <span>•</span>
                    <span>{html.escape(read_time)}</span>
                </div>
                <p class="text-sm sm:text-base text-ink-700 bg-silk-100/90 border-l-4 border-gold-500 px-4 py-3 rounded-r-xl leading-relaxed">{html.escape(summary)}</p>
            </header>

            {hero_block}

            <div class="text-sm sm:text-base text-ink-700 leading-relaxed space-y-4">
                {body_html}
            </div>

            <div class="flex flex-wrap items-center gap-2 pt-2">
                {tags_html}
            </div>

            <div class="pt-5 border-t border-gold-600/20 flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-silk-100/90 rounded-2xl p-4 sm:p-5 border border-gold-600/20">
                <div class="space-y-1">
                    <p class="text-xs text-ink-500 italic leading-relaxed">{html.escape(citation)}</p>
                    <p class="text-xs text-jade-900 font-medium">Cần tư vấn tình trạng cá nhân? Nhắn trực tiếp Y sỹ YHCT Bằng DY (0898 765 865).</p>
                </div>
                <a href="https://zalo.me/0898765865" target="_blank" rel="noopener noreferrer" class="shrink-0 inline-flex items-center justify-center px-5 py-2.5 rounded-xl bg-jade-900 hover:bg-jade-800 text-silk-50 text-xs sm:text-sm font-semibold transition-colors">
                    Trao đổi qua Zalo
                </a>
            </div>

            <section class="pt-6 border-t-2 border-dashed border-gold-600/30 space-y-4">
                <div>
                    <span class="text-[11px] font-bold uppercase tracking-widest text-cinnabar-700">Đọc Tiếp Chuyên Đề</span>
                    <h2 class="font-serif text-2xl sm:text-3xl font-bold text-jade-900">Chuyên đề chuyên môn liên quan</h2>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    {related_html}
                </div>
            </section>
        </article>
    </main>

    <!-- Sticky Mobile Bar -->
    <div class="md:hidden fixed bottom-0 inset-x-0 z-40 bg-jade-950/95 backdrop-blur-md border-t border-gold-500/40 px-2.5 py-2 shadow-2xl">
        <div class="grid grid-cols-3 gap-2">
            <a href="tel:0898765865" class="flex items-center justify-center gap-1.5 py-2.5 px-2 rounded-xl bg-jade-900 text-silk-50 border border-gold-500/30 text-xs font-semibold">📞 Gọi ngay</a>
            <a href="https://zalo.me/0898765865" target="_blank" rel="noopener noreferrer" class="flex items-center justify-center gap-1.5 py-2.5 px-2 rounded-xl bg-gold-500 text-jade-950 text-xs font-bold shadow-sm">💬 Nhắn Zalo</a>
            <a href="../../" class="flex items-center justify-center gap-1.5 py-2.5 px-2 rounded-xl bg-silk-50/15 text-silk-50 border border-silk-50/20 text-xs font-semibold">🏠 Trang chủ</a>
        </div>
    </div>

    <!-- Image Lightbox -->
    <div id="page-lightbox" class="fixed inset-0 z-50 hidden items-center justify-center p-4 bg-jade-950/90 backdrop-blur-sm">
        <div class="max-w-4xl w-full bg-silk-50 rounded-3xl overflow-hidden border border-gold-500/40 shadow-2xl">
            <div class="flex items-center justify-between gap-3 px-5 py-3.5 bg-jade-900 text-silk-50">
                <div class="flex items-center gap-2.5 min-w-0">
                    <span id="lb-counter" class="hidden px-2.5 py-0.5 rounded-full bg-gold-500/20 text-gold-300 text-[11px] font-bold shrink-0"></span>
                    <p id="lb-caption" class="text-xs sm:text-sm font-medium truncate sm:whitespace-normal"></p>
                </div>
                <button type="button" id="lb-close" aria-label="Đóng ảnh" class="w-8 h-8 rounded-full bg-jade-950 hover:bg-cinnabar-700 text-silk-50 flex items-center justify-center font-bold shrink-0">✕</button>
            </div>
            <div class="relative p-3 bg-jade-950 flex items-center justify-center">
                <button type="button" id="lb-prev" aria-label="Ảnh trước" class="hidden absolute left-4 top-1/2 -translate-y-1/2 w-10 h-10 rounded-full bg-jade-900/85 hover:bg-jade-800 text-silk-50 border border-gold-500/40 flex items-center justify-center text-xl font-bold shadow-lg">‹</button>
                <img id="lb-img" src="" alt="Tư liệu y khoa" class="max-h-[75vh] w-auto object-contain rounded-xl">
                <button type="button" id="lb-next" aria-label="Ảnh tiếp theo" class="hidden absolute right-4 top-1/2 -translate-y-1/2 w-10 h-10 rounded-full bg-jade-900/85 hover:bg-jade-800 text-silk-50 border border-gold-500/40 flex items-center justify-center text-xl font-bold shadow-lg">›</button>
            </div>
        </div>
    </div>

    <script>
        const gallery = {gallery_json};
        let currentIdx = 0;

        function setHeroSlide(idx) {{
            if (!gallery.length) return;
            currentIdx = ((idx % gallery.length) + gallery.length) % gallery.length;
            const item = gallery[currentIdx];
            const heroImg = document.getElementById('page-hero-img');
            const counter = document.getElementById('page-hero-counter');
            const caption = document.getElementById('page-hero-caption');
            if (heroImg) {{
                heroImg.src = item.src;
                heroImg.alt = item.alt || '';
                heroImg.className = item.contain
                    ? 'w-full max-h-[28rem] object-contain bg-white p-2 cursor-zoom-in'
                    : 'w-full max-h-[28rem] object-cover object-center cursor-zoom-in';
            }}
            if (counter && gallery.length > 1) counter.textContent = `Ảnh ${{currentIdx + 1}} / ${{gallery.length}}`;
            if (caption) caption.textContent = item.caption || item.alt || '';
            document.querySelectorAll('[data-thumb-idx]').forEach((btn, i) => {{
                btn.className = `relative shrink-0 rounded-xl overflow-hidden border-2 transition-all ${{i === currentIdx ? 'border-jade-900 ring-2 ring-gold-500/40' : 'border-transparent opacity-75 hover:opacity-100'}}`;
            }});
        }}

        const lb = document.getElementById('page-lightbox');
        const lbImg = document.getElementById('lb-img');
        const lbCap = document.getElementById('lb-caption');
        const lbCounter = document.getElementById('lb-counter');
        const lbPrev = document.getElementById('lb-prev');
        const lbNext = document.getElementById('lb-next');
        let lbIdx = 0;

        function renderLb() {{
            if (!gallery.length || !lbImg) return;
            const item = gallery[lbIdx];
            lbImg.src = item.src;
            lbImg.alt = item.alt || '';
            if (lbCap) lbCap.textContent = item.caption || item.alt || '';
            const multi = gallery.length > 1;
            if (lbCounter) {{
                lbCounter.textContent = multi ? `${{lbIdx + 1}} / ${{gallery.length}}` : '';
                lbCounter.classList.toggle('hidden', !multi);
            }}
            if (lbPrev) lbPrev.classList.toggle('hidden', !multi);
            if (lbNext) lbNext.classList.toggle('hidden', !multi);
        }}

        function openLb(idx) {{
            if (!gallery.length || !lb) return;
            lbIdx = ((idx % gallery.length) + gallery.length) % gallery.length;
            renderLb();
            lb.classList.remove('hidden');
            lb.classList.add('flex');
            document.body.style.overflow = 'hidden';
        }}

        function closeLb() {{
            if (!lb) return;
            lb.classList.add('hidden');
            lb.classList.remove('flex');
            document.body.style.overflow = '';
        }}

        document.getElementById('page-hero-img')?.addEventListener('click', () => openLb(currentIdx));
        document.getElementById('page-zoom-btn')?.addEventListener('click', () => openLb(currentIdx));
        document.getElementById('page-gallery-prev')?.addEventListener('click', () => setHeroSlide(currentIdx - 1));
        document.getElementById('page-gallery-next')?.addEventListener('click', () => setHeroSlide(currentIdx + 1));
        document.getElementById('page-gallery-thumbs')?.addEventListener('click', (e) => {{
            const btn = e.target.closest('[data-thumb-idx]');
            if (btn) setHeroSlide(Number(btn.dataset.thumbIdx) || 0);
        }});
        document.querySelectorAll('[data-open-lightbox]').forEach((el) => {{
            el.addEventListener('click', () => openLb(Number(el.dataset.openLightbox) || 0));
        }});

        document.getElementById('lb-close')?.addEventListener('click', closeLb);
        lb?.addEventListener('click', (e) => {{ if (e.target === lb) closeLb(); }});
        lbPrev?.addEventListener('click', () => openLb(lbIdx - 1));
        lbNext?.addEventListener('click', () => openLb(lbIdx + 1));
        document.addEventListener('keydown', (e) => {{
            if (!lb || lb.classList.contains('hidden')) return;
            if (e.key === 'Escape') closeLb();
            else if (e.key === 'ArrowLeft') openLb(lbIdx - 1);
            else if (e.key === 'ArrowRight') openLb(lbIdx + 1);
        }});

        document.getElementById('copy-share-btn')?.addEventListener('click', () => {{
            navigator.clipboard?.writeText(window.location.href).catch(() => {{}});
            const label = document.getElementById('copy-share-label');
            if (label) {{
                label.textContent = 'Đã chép link!';
                setTimeout(() => {{ label.textContent = 'Sao chép link chia sẻ'; }}, 2000);
            }}
        }});
    </script>
</body>
</html>
"""


def generate_seo_pages(
    articles_path: Path,
    output_dir: Path,
    base_url: str = DEFAULT_SITE_URL,
    now_utc: datetime | None = None,
) -> tuple[int, int]:
    now = now_utc or datetime.now(timezone.utc)
    raw_data = json.loads(articles_path.read_text(encoding="utf-8"))
    items = raw_data if isinstance(raw_data, list) else raw_data.get("articles", [])

    published: list[dict] = []
    for item in items:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        pub_dt = parse_iso_datetime(str(item.get("publishDate") or ""))
        if pub_dt is not None and pub_dt <= now:
            published.append(item)

    output_dir.mkdir(parents=True, exist_ok=True)
    for art in published:
        art_dir = output_dir / str(art["id"]).strip()
        art_dir.mkdir(parents=True, exist_ok=True)
        (art_dir / "index.html").write_text(
            render_article_page(art, published, base_url),
            encoding="utf-8",
        )
    return len(published), len(items)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate per-article static SEO & Open Graph pages under bai-viet/<id>/index.html")
    parser.add_argument("--articles", default="articles.json", help="Path to articles.json")
    parser.add_argument("--out-dir", default="bai-viet", help="Output directory for static article pages")
    parser.add_argument("--base-url", default=DEFAULT_SITE_URL, help="Canonical base URL")
    args = parser.parse_args()

    pub_count, total_count = generate_seo_pages(
        Path(args.articles),
        Path(args.out_dir),
        args.base_url,
    )
    print(f"Generated {pub_count}/{total_count} SEO article pages in {args.out_dir}/.")


if __name__ == "__main__":
    main()
