#!/usr/bin/env python3
"""
Mộc Tâm Content Studio — Công cụ cục bộ giúp Y sỹ YHCT Bằng DY:
1. Nhập thông tin đầu vào về bệnh lý & hình ảnh (lưu vào content-inbox/).
2. Duyệt & chỉnh sửa song song Bài Website (articles.json) và Bài Facebook ngắn gọn.
3. Tự động gắn watermark "Mộc Tâm : 0898765865", cập nhật articles.json & sitemap.xml.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
STUDIO_HTML = ROOT_DIR / "studio" / "index.html"
ARTICLES_PATH = ROOT_DIR / "articles.json"
INBOX_DIR = ROOT_DIR / "content-inbox"
PUBLISHED_DIR = ROOT_DIR / "content-published"
IMAGES_DIR = ROOT_DIR / "images"

SITE_BASE_URL = "https://xn--yhct-tcs-qcb.vn/"


def slugify_vi(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFD", text)
    ascii_text = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug[:72] or f"chuyen-de-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}"


def load_articles() -> list[dict]:
    if not ARTICLES_PATH.exists():
        return []
    raw = json.loads(ARTICLES_PATH.read_text(encoding="utf-8"))
    return raw if isinstance(raw, list) else raw.get("articles", [])


def save_articles(articles: list[dict]) -> None:
    ARTICLES_PATH.write_text(
        json.dumps(articles, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def next_tue_fri_slots(existing_articles: list[dict], count: int = 6) -> list[str]:
    tz = dt.timezone(dt.timedelta(hours=7))
    now = dt.datetime.now(tz)
    used_dates = set()
    for art in existing_articles:
        pub = str(art.get("publishDate", ""))
        if len(pub) >= 10:
            used_dates.add(pub[:10])

    slots: list[str] = []
    cursor = now.date()
    while len(slots) < count:
        if cursor.weekday() in (1, 3, 5):  # Thứ 3 (1), Thứ 5 (3), Thứ 7 (5) — 3 bài/tuần
            candidate = dt.datetime(cursor.year, cursor.month, cursor.day, 7, 30, 0, tzinfo=tz)
            if candidate > now and cursor.isoformat() not in used_dates:
                slots.append(candidate.isoformat())
        cursor += dt.timedelta(days=1)
    return slots


def next_article_code(existing_articles: list[dict]) -> str:
    max_num = 0
    for art in existing_articles:
        m = re.search(r"(\d+)", str(art.get("code", "")))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"Chuyên Đề {max_num + 1:02d}"


def run_watermark_tool() -> str:
    swift_script = ROOT_DIR / "scripts" / "watermark-images.swift"
    py_script = ROOT_DIR / "scripts" / "watermark-images.py"
    if sys.platform == "darwin" and swift_script.exists():
        env = os.environ.copy()
        env["TMPDIR"] = "/tmp"
        proc = subprocess.run(
            ["swift", "-Xcc", "-fmodules-cache-path=/tmp/swift_cache", str(swift_script)],
            cwd=str(ROOT_DIR),
            env=env,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    if py_script.exists():
        proc = subprocess.run(
            [sys.executable, str(py_script)],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
        raise RuntimeError(proc.stderr.strip() or "Lỗi chạy công cụ gắn watermark")
    raise RuntimeError("Không tìm thấy script gắn watermark")


def run_sitemap_generator() -> str:
    gen_script = ROOT_DIR / "scripts" / "generate-sitemap.py"
    proc = subprocess.run(
        [sys.executable, str(gen_script)],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "Lỗi tạo sitemap.xml")
    return proc.stdout.strip()


def build_quick_draft(input_data: dict, existing_articles: list[dict]) -> dict:
    slug = input_data["slug"]
    title = input_data.get("title", "").strip()
    topic = input_data.get("topic", "Tác động cột sống")
    sub_topic = input_data.get("subTopic", "Cột sống")
    symptoms = input_data.get("symptoms", "").strip()
    findings = input_data.get("clinicalFindings", "").strip()
    treatment = input_data.get("treatmentNotes", "").strip()
    safety = input_data.get("safetyNotes", "").strip()
    publish_date = input_data.get("targetPublishDate") or next_tue_fri_slots(existing_articles, 1)[0]
    code = next_article_code(existing_articles)
    assets = input_data.get("assets", [])
    primary_asset = assets[0] if assets else ""

    paragraphs = []
    if symptoms:
        paragraphs.append(
            f"<strong>1. Biểu hiện thường gặp từ thực tế thăm khám:</strong><br>{symptoms.replace(chr(10), '<br>')}"
        )
    if findings:
        paragraphs.append(
            f"<strong>2. Phân tích chuyên môn theo YHCT &amp; Tác động cột sống:</strong><br>{findings.replace(chr(10), '<br>')}"
        )
    if treatment:
        paragraphs.append(
            f"<strong>3. Hướng chăm sóc &amp; phục hồi an toàn:</strong><br>{treatment.replace(chr(10), '<br>')}"
        )
    if safety:
        paragraphs.append(
            f"<strong>4. Lưu ý an toàn y khoa cần nhớ:</strong><br>{safety.replace(chr(10), '<br>')}"
        )
    if not paragraphs:
        paragraphs.append(
            "<strong>Chia sẻ chuyên môn từ Y sỹ YHCT Bằng DY:</strong><br>Nội dung đang được biên tập chi tiết theo chuẩn giáo trình Học viện Y Dược học Cổ truyền Việt Nam (BV Tuệ Tĩnh)."
        )

    article_url = f"{SITE_BASE_URL}bai-viet/{slug}/"
    summary_text = (symptoms or findings or title).replace("\n", " ").strip()[:180]
    if len(summary_text) >= 178:
        summary_text = summary_text.rsplit(" ", 1)[0] + "..."

    website_draft = {
        "id": slug,
        "code": code,
        "topic": topic,
        "subTopic": sub_topic,
        "badge": f"{code} • {sub_topic}",
        "badgeTheme": "gold",
        "gradient": "from-jade-900 via-jade-800 to-jade-950",
        "category": f"{code} • {topic}",
        "title": title,
        "summary": summary_text,
        "image": f"images/{slug}{Path(primary_asset).suffix.lower()}" if primary_asset else "",
        "imageAlt": f"{title} - Mộc Tâm Dưỡng Cốt Nhuận Bì",
        "imageContain": False,
        "readingTime": "5 phút đọc",
        "author": "Y sỹ YHCT Bằng DY",
        "publishDate": publish_date,
        "tags": [sub_topic, topic, "Y sỹ YHCT Bằng DY", "Mộc Tâm"],
        "paragraphs": paragraphs,
        "citation": "Nguồn trích dẫn: Ghi chép lâm sàng tại Mộc Tâm - Dưỡng Cốt Nhuận Bì (Y sỹ YHCT Bằng DY biên soạn).",
    }

    fb_bullets = []
    if symptoms:
        fb_bullets.append(f"• Biểu hiện hay gặp: {symptoms.splitlines()[0]}")
    if findings:
        fb_bullets.append(f"• Góc nhìn YHCT: {findings.splitlines()[0]}")
    if treatment:
        fb_bullets.append(f"• Chăm sóc đúng cách: {treatment.splitlines()[0]}")
    if safety:
        fb_bullets.append(f"⚠ Lưu ý an toàn: {safety.splitlines()[0]}")

    fb_lines = [
        f"🌿 {title.upper()}",
        "",
        "Trong quá trình thăm khám tại Mộc Tâm - Dưỡng Cốt Nhuận Bì, Y sỹ YHCT Bằng DY gặp rất nhiều cô bác, anh chị băn khoăn về tình trạng này:",
        *fb_bullets,
        "",
        f"📖 Đọc phân tích đầy đủ chuẩn y khoa tại: {article_url}",
        "📞 Cần trao đổi tình trạng cá nhân, nhắn Zalo Y sỹ YHCT Bằng DY: 0898 765 865",
        "📍 Phúc Thịnh, Hà Nội (Nam Hồng, Đông Anh cũ)",
        "",
        "#MocTamDuongCotNhuanBi #YsyYHCTBangDY #TacDongCotSong #YHCT #DuongSinh",
    ]

    return {
        "slug": slug,
        "status": "pending_review",
        "updatedAt": dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat(),
        "inboxAsset": primary_asset,
        "websiteDraft": website_draft,
        "facebookDraft": "\n".join(fb_lines),
    }


def list_inbox_items() -> list[dict]:
    if not INBOX_DIR.exists():
        return []
    items: list[dict] = []
    for folder in sorted(INBOX_DIR.iterdir(), reverse=True):
        if not folder.is_dir():
            continue
        input_file = folder / "input.json"
        if not input_file.exists():
            continue
        try:
            inp = json.loads(input_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        draft_file = folder / "draft.json"
        draft = None
        if draft_file.exists():
            try:
                draft = json.loads(draft_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                draft = None
        assets_dir = folder / "assets"
        assets = []
        if assets_dir.exists():
            assets = [
                f"content-inbox/{folder.name}/assets/{p.name}"
                for p in sorted(assets_dir.iterdir())
                if p.is_file()
            ]
        status = (draft or {}).get("status") or inp.get("status") or "awaiting_ai"
        items.append(
            {
                "slug": folder.name,
                "status": status,
                "input": inp,
                "draft": draft,
                "assets": assets,
            }
        )
    return items


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "MocTamStudio/1.0"

    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in ("/", "/index.html"):
            if not STUDIO_HTML.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "Missing studio/index.html")
                return
            content = STUDIO_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/api/state":
            articles = load_articles()
            self._send_json(
                {
                    "ok": True,
                    "siteBaseUrl": SITE_BASE_URL,
                    "articles": articles,
                    "nextSlots": next_tue_fri_slots(articles, 6),
                    "nextCode": next_article_code(articles),
                    "inbox": list_inbox_items(),
                }
            )
            return

        if path.startswith("/files/"):
            rel = path[len("/files/") :].lstrip("/")
            target = (ROOT_DIR / rel).resolve()
            if not str(target).startswith(str(ROOT_DIR.resolve())) or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            body = self._read_json()
        except Exception as exc:
            self._send_json({"ok": False, "error": f"Dữ liệu JSON không hợp lệ: {exc}"}, 400)
            return

        if parsed.path == "/api/inbox":
            title = str(body.get("title", "")).strip()
            if not title:
                self._send_json({"ok": False, "error": "Vui lòng nhập tên bệnh / tiêu đề chủ đề."}, 400)
                return

            base_slug = slugify_vi(title)
            slug = base_slug
            idx = 2
            while (INBOX_DIR / slug).exists():
                slug = f"{base_slug}-{idx}"
                idx += 1

            folder = INBOX_DIR / slug
            assets_dir = folder / "assets"
            assets_dir.mkdir(parents=True, exist_ok=True)

            saved_assets: list[str] = []
            for img_idx, img_obj in enumerate(body.get("images") or [], start=1):
                data_url = str(img_obj.get("dataUrl", ""))
                orig_name = str(img_obj.get("name", f"image-{img_idx}.jpg"))
                if ";base64," not in data_url:
                    continue
                header, b64 = data_url.split(";base64,", 1)
                ext = Path(orig_name).suffix.lower()
                if ext not in (".jpg", ".jpeg", ".png"):
                    ext = ".png" if "png" in header.lower() else ".jpg"
                safe_name = f"{slug}-{img_idx}{ext}"
                (assets_dir / safe_name).write_bytes(base64.b64decode(b64))
                saved_assets.append(f"content-inbox/{slug}/assets/{safe_name}")

            articles = load_articles()
            create_quick = bool(body.get("createQuickDraft", False))
            input_payload = {
                "slug": slug,
                "createdAt": dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat(),
                "status": "pending_review" if create_quick else "awaiting_ai",
                "title": title,
                "topic": body.get("topic", "Tác động cột sống"),
                "subTopic": body.get("subTopic", "Cột sống"),
                "symptoms": body.get("symptoms", ""),
                "clinicalFindings": body.get("clinicalFindings", ""),
                "treatmentNotes": body.get("treatmentNotes", ""),
                "safetyNotes": body.get("safetyNotes", ""),
                "targetPublishDate": body.get("targetPublishDate") or next_tue_fri_slots(articles, 1)[0],
                "assets": saved_assets,
            }
            (folder / "input.json").write_text(
                json.dumps(input_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            md_lines = [
                f"# Hồ sơ đầu vào: {title}",
                f"- **Slug:** `{slug}`",
                f"- **Nhóm chủ đề:** {input_payload['topic']} / {input_payload['subTopic']}",
                f"- **Lịch dự kiến:** {input_payload['targetPublishDate']}",
                f"- **Hình ảnh đính kèm:** {', '.join(saved_assets) if saved_assets else 'Không có'}",
                "",
                "## Triệu chứng & Bối cảnh bệnh",
                input_payload["symptoms"] or "_(Chưa nhập)_",
                "",
                "## Trọng điểm / Huyệt vị / Thảo dược",
                input_payload["clinicalFindings"] or "_(Chưa nhập)_",
                "",
                "## Hướng xử trí & Chăm sóc tại nhà",
                input_payload["treatmentNotes"] or "_(Chưa nhập)_",
                "",
                "## Lưu ý an toàn / Chống chỉ định",
                input_payload["safetyNotes"] or "_(Chưa nhập)_",
            ]
            (folder / "input.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

            if create_quick:
                draft = build_quick_draft(input_payload, articles)
                (folder / "draft.json").write_text(
                    json.dumps(draft, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )

            ai_prompt = (
                f"Hãy xử lý hồ sơ `{slug}` trong thư mục `content-inbox/{slug}/` theo quy trình "
                f"`.agents/skills/yhct-content-pipeline/SKILL.md`: đọc thông tin bệnh + xem ảnh đính kèm, "
                f"phân tích chuẩn y khoa YHCT và dựng sẵn 2 bản nháp (Bài Website + Bài Facebook ngắn gọn) "
                f"lưu vào `content-inbox/{slug}/draft.json` để tôi duyệt."
            )
            self._send_json({"ok": True, "slug": slug, "aiPrompt": ai_prompt, "quickDraft": create_quick})
            return

        if parsed.path == "/api/draft/save":
            slug = str(body.get("slug", "")).strip()
            folder = (INBOX_DIR / slug).resolve()
            if not slug or not str(folder).startswith(str(INBOX_DIR.resolve())) or not folder.is_dir():
                self._send_json({"ok": False, "error": "Không tìm thấy hồ sơ cần lưu."}, 404)
                return
            draft_path = folder / "draft.json"
            existing = {}
            if draft_path.exists():
                existing = json.loads(draft_path.read_text(encoding="utf-8"))
            existing["slug"] = slug
            existing["status"] = existing.get("status", "pending_review")
            existing["updatedAt"] = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat()
            existing["websiteDraft"] = body.get("websiteDraft", existing.get("websiteDraft", {}))
            existing["facebookDraft"] = body.get("facebookDraft", existing.get("facebookDraft", ""))
            draft_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json({"ok": True})
            return

        if parsed.path == "/api/approve":
            slug = str(body.get("slug", "")).strip()
            website_draft = body.get("websiteDraft") or {}
            facebook_draft = str(body.get("facebookDraft", "")).strip()
            if not website_draft.get("id") or not website_draft.get("title"):
                self._send_json({"ok": False, "error": "Bài Website phải có đủ mã ID và Tiêu đề."}, 400)
                return

            article_id = slugify_vi(str(website_draft["id"]))
            website_draft["id"] = article_id

            folder = (INBOX_DIR / slug).resolve() if slug else None
            inbox_asset_rel = str(body.get("inboxAsset", "")).strip()
            published_image_rel = str(website_draft.get("image", "")).strip()

            # Nếu có ảnh từ content-inbox, copy ảnh đại diện + các ảnh bổ sung ra images/ và gắn watermark
            watermark_log = ""
            gallery_items: list[dict] = []
            if inbox_asset_rel:
                src_img = (ROOT_DIR / inbox_asset_rel).resolve()
                if str(src_img).startswith(str(INBOX_DIR.resolve())) and src_img.is_file():
                    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
                    dest_rel = f"images/{article_id}{src_img.suffix.lower()}"
                    dest_img = ROOT_DIR / dest_rel
                    shutil.copy2(src_img, dest_img)
                    website_draft["image"] = dest_rel
                    published_image_rel = dest_rel
                    gallery_items.append(
                        {
                            "src": dest_rel,
                            "alt": str(website_draft.get("imageAlt") or website_draft.get("title") or ""),
                            "caption": str(website_draft.get("imageAlt") or website_draft.get("title") or ""),
                        }
                    )

                    assets_dir = (folder / "assets") if folder else None
                    if assets_dir and assets_dir.is_dir():
                        extra_idx = 2
                        for extra_file in sorted(assets_dir.iterdir()):
                            if not extra_file.is_file() or extra_file.resolve() == src_img:
                                continue
                            if extra_file.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                                continue
                            extra_rel = f"images/{article_id}-{extra_idx}{extra_file.suffix.lower()}"
                            shutil.copy2(extra_file, ROOT_DIR / extra_rel)
                            gallery_items.append(
                                {
                                    "src": extra_rel,
                                    "alt": f"{website_draft.get('title', article_id)} — Hình {extra_idx}",
                                    "caption": f"{website_draft.get('title', article_id)} (Ảnh thực tế #{extra_idx})",
                                }
                            )
                            extra_idx += 1

                    if len(gallery_items) > 1:
                        website_draft["gallery"] = gallery_items
                    watermark_log = run_watermark_tool()
            elif published_image_rel and (ROOT_DIR / published_image_rel).is_file():
                watermark_log = run_watermark_tool()

            # Cập nhật articles.json
            articles = load_articles()
            replaced = False
            for i, art in enumerate(articles):
                if art.get("id") == article_id:
                    articles[i] = website_draft
                    replaced = True
                    break
            if not replaced:
                articles.append(website_draft)
            save_articles(articles)

            sitemap_log = run_sitemap_generator()

            # Lưu gói đã xuất bản trong content-published/<article_id>/
            pub_folder = PUBLISHED_DIR / article_id
            pub_folder.mkdir(parents=True, exist_ok=True)
            (pub_folder / "facebook-post.txt").write_text(facebook_draft + "\n", encoding="utf-8")
            (pub_folder / "article-published.json").write_text(
                json.dumps(website_draft, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            if published_image_rel and (ROOT_DIR / published_image_rel).is_file():
                shutil.copy2(ROOT_DIR / published_image_rel, pub_folder / Path(published_image_rel).name)

            # Đánh dấu đã duyệt trong content-inbox/<slug>/
            if folder and folder.is_dir():
                draft_path = folder / "draft.json"
                draft_data = {
                    "slug": slug,
                    "status": "approved",
                    "approvedAt": dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat(),
                    "inboxAsset": inbox_asset_rel,
                    "websiteDraft": website_draft,
                    "facebookDraft": facebook_draft,
                }
                draft_path.write_text(json.dumps(draft_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            self._send_json(
                {
                    "ok": True,
                    "articleId": article_id,
                    "publishDate": website_draft.get("publishDate"),
                    "image": published_image_rel,
                    "watermarkLog": watermark_log,
                    "sitemapLog": sitemap_log,
                    "facebookDraft": facebook_draft,
                }
            )
            return

        if parsed.path == "/api/inbox/delete":
            slug = str(body.get("slug", "")).strip()
            folder = (INBOX_DIR / slug).resolve()
            if not slug or not str(folder).startswith(str(INBOX_DIR.resolve())) or not folder.is_dir():
                self._send_json({"ok": False, "error": "Không tìm thấy hồ sơ để xóa."}, 404)
                return
            shutil.rmtree(folder)
            self._send_json({"ok": True})
            return

        self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Mộc Tâm Content Studio local server")
    parser.add_argument("--port", type=int, default=8787, help="Port to listen on (default 8787)")
    parser.add_argument("--open-browser", action="store_true", help="Open Studio in default browser")
    args = parser.parse_args()

    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    PUBLISHED_DIR.mkdir(parents=True, exist_ok=True)

    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioHandler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Mộc Tâm Content Studio đang chạy tại: {url}")
    print("Nhấn Ctrl+C hoặc đóng cửa sổ Terminal để dừng công cụ.")
    if args.open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng Mộc Tâm Content Studio.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
