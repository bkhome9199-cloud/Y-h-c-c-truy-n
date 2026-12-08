---
trigger: always_on
description: Quy định bắt buộc gắn watermark bản quyền Mộc Tâm : 0898765865 lên mọi hình ảnh đưa lên website
---

# Quy Định Gắn Watermark Hình Ảnh (`Mộc Tâm : 0898765865`)

Mọi hình ảnh (`.jpg`, `.jpeg`, `.png`) đưa lên website **Mộc Tâm - Dưỡng Cốt Nhuận Bì** (Y sỹ YHCT Bằng DY) đều **bắt buộc phải được gắn watermark** nội dung chính xác:

`Mộc Tâm : 0898765865`

## Quy trình bắt buộc khi thêm hoặc thay đổi ảnh
1. Không bao giờ commit hay đăng ảnh thô chưa gắn watermark lên website.
2. Sau khi thêm hoặc cập nhật bất kỳ tệp ảnh nào, chạy công cụ gắn watermark tự động (chỉ xử lý các ảnh mới chưa có trong `.watermark-manifest.json`, tuyệt đối không gắn chồng 2 lần lên ảnh cũ):
   - Trên macOS: `TMPDIR=/tmp swift -Xcc -fmodules-cache-path=/tmp/swift_cache scripts/watermark-images.swift`
   - Trên Linux / CI (có Pillow): `python3 scripts/watermark-images.py`
3. Luôn commit kèm tệp `.watermark-manifest.json` đã cập nhật cùng với các tệp ảnh mới để giữ đồng bộ trạng thái chống trùng lặp.
4. Duy trì tác vụ tự động gắn watermark trong `.github/workflows/scheduled-publish.yml` như lớp bảo vệ dự phòng khi có ảnh được tải trực tiếp lên GitHub.
