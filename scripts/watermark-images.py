#!/usr/bin/env python3
"""
Tự động gắn watermark "Mộc Tâm : 0898765865" cho mọi ảnh mới chưa có trong .watermark-manifest.json.
Dùng cho môi trường Linux / GitHub Actions (Pillow). Trên macOS có thể chạy scripts/watermark-images.swift.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

WATERMARK_TEXT = "Mộc Tâm : 0898765865"
MANIFEST_FILE = ".watermark-manifest.json"
SUPPORTED_EXTS = {".jpg", ".jpeg", ".png"}
EXCLUDED_PREFIXES = (".git/", "scripts/", ".agents/", ".github/", "content-inbox/", "content-published/", "studio/")

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/HelveticaNeue.ttc",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def apply_watermark(path: Path) -> None:
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img).convert("RGBA")
        w, h = img.size
        min_dim = min(w, h)
        max_dim = max(w, h)

        # Lớp 1: Chữ chìm chéo nhẹ chống cắt ghép
        tile_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        tile_font_size = max(16, int(min_dim * 0.032))
        tile_font = load_font(tile_font_size)

        tmp_draw = ImageDraw.Draw(tile_layer)
        bbox = tmp_draw.textbbox((0, 0), WATERMARK_TEXT, font=tile_font)
        tw = max(1, bbox[2] - bbox[0])
        th = max(1, bbox[3] - bbox[1])

        step_x = max(int(tw * 1.45), int(min_dim * 0.42))
        step_y = max(int(th * 4.2), int(min_dim * 0.24))

        big_size = int(max_dim * 2.2)
        big_layer = Image.new("RGBA", (big_size, big_size), (0, 0, 0, 0))
        big_draw = ImageDraw.Draw(big_layer)

        row_idx = 0
        for y in range(0, big_size, step_y):
            x_offset = 0 if row_idx % 2 == 0 else step_x // 2
            for x in range(x_offset, big_size, step_x):
                big_draw.text((x + 1, y + 1), WATERMARK_TEXT, font=tile_font, fill=(10, 33, 24, 38))
                big_draw.text((x, y), WATERMARK_TEXT, font=tile_font, fill=(250, 248, 243, 56))
            row_idx += 1

        rotated = big_layer.rotate(26, resample=Image.Resampling.BICUBIC)
        cx = (rotated.width - w) // 2
        cy = (rotated.height - h) // 2
        tile_layer = rotated.crop((cx, cy, cx + w, cy + h))

        # Lớp 2: Nhãn bản quyền sắc nét ở góc dưới bên phải
        badge_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        badge_draw = ImageDraw.Draw(badge_layer)
        badge_font_size = max(14, int(min_dim * 0.026))
        badge_font = load_font(badge_font_size)

        bb = badge_draw.textbbox((0, 0), WATERMARK_TEXT, font=badge_font)
        btw = bb[2] - bb[0]
        bth = bb[3] - bb[1]
        pad_x = int(badge_font_size * 0.85)
        pad_y = int(badge_font_size * 0.45)
        margin = max(14, int(min_dim * 0.025))

        pill_w = btw + pad_x * 2
        pill_h = bth + pad_y * 2
        x1 = w - margin
        y1 = h - margin
        x0 = x1 - pill_w
        y0 = y1 - pill_h

        badge_draw.rounded_rectangle(
            [x0, y0, x1, y1],
            radius=pill_h // 2,
            fill=(10, 33, 24, 199),
            outline=(212, 175, 55, 191),
            width=max(1, int(min_dim * 0.002)),
        )
        badge_draw.text((x0 + pad_x - bb[0], y0 + pad_y - bb[1]), WATERMARK_TEXT, font=badge_font, fill=(237, 216, 142, 245))

        combined = Image.alpha_composite(img, tile_layer)
        combined = Image.alpha_composite(combined, badge_layer)

        ext = path.suffix.lower()
        if ext == ".png":
            combined.save(path, format="PNG", optimize=True)
        else:
            combined.convert("RGB").save(path, format="JPEG", quality=90, optimize=True)


def main() -> None:
    root = Path.cwd()
    manifest_path = root / MANIFEST_FILE
    manifest: dict[str, str] = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    image_files = sorted(
        p for p in root.rglob("*")
        if p.is_file()
        and p.suffix.lower() in SUPPORTED_EXTS
        and not p.relative_to(root).as_posix().startswith(EXCLUDED_PREFIXES)
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
    )

    processed = 0
    skipped = 0
    for path in image_files:
        rel = path.relative_to(root).as_posix()
        current_hash = sha256_file(path)
        if manifest.get(rel) == current_hash:
            skipped += 1
            continue
        apply_watermark(path)
        manifest[rel] = sha256_file(path)
        processed += 1
        print(f"Watermarked: {rel}")

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Done. Watermarked: {processed}, Skipped (already watermarked): {skipped}")


if __name__ == "__main__":
    main()
