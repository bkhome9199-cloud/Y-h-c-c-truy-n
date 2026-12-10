---
name: yhct-content-pipeline
description: >-
  Quy trình phân tích thông tin bệnh lý và hình ảnh lâm sàng đầu vào để dựng song song
  bài viết chuyên môn cho Website (articles.json) và bài đăng Facebook ngắn gọn của
  Y sỹ YHCT Bằng DY (Mộc Tâm - Dưỡng Cốt Nhuận Bì), sau đó duyệt, gắn watermark và
  lên lịch xuất bản tự động. Kích hoạt khi người dùng cung cấp thông tin ca bệnh,
  hình ảnh, hoặc yêu cầu xử lý hồ sơ trong content-inbox.
---

# Quy Trình Lên Bài Website & Facebook (Mộc Tâm - Dưỡng Cốt Nhuận Bì)

Sử dụng quy trình 4 bước dưới đây khi Y sỹ YHCT Bằng DY cung cấp thông tin đầu vào về bệnh lý, ca lâm sàng hoặc hình ảnh (qua chat trực tiếp hoặc qua công cụ Mộc Tâm Content Studio lưu trong `content-inbox/<slug>/`).

## Bước 1: Đọc & Phân tích thông tin đầu vào
1. Nếu có thư mục hồ sơ trong `content-inbox/<slug>/`:
   - Đọc `content-inbox/<slug>/input.json` (và `input.md` nếu có).
   - Xem từng tệp ảnh trong `content-inbox/<slug>/assets/` bằng `read_file` để kiểm tra nội dung ảnh, góc chụp, tính rõ nét và quyền riêng tư người bệnh.
2. Đọc nhanh `articles.json` để:
   - Nắm các `id`, `code` (`Chuyên Đề ...`) và `publishDate` hiện có nhằm tránh trùng lặp.
   - Tìm các bài cùng `topic` / `subTopic` để liên kết mạch chuyên môn.
3. Phân tích chuyên môn theo chuẩn YHCT & TĐCS (giáo trình Học viện Y Dược học Cổ truyền Việt Nam – BV Tuệ Tĩnh):
   - Xác định nhóm chủ đề chính (`topic`): `"Tác động cột sống"`, `"Chăm sóc da dưỡng sinh"`, hoặc `"Nam dược & Dưỡng sinh"`.
   - Xác định nhóm chuyên sâu (`subTopic`): `"Cột sống"`, `"Cổ vai gáy"`, `"Chăm sóc da dưỡng sinh"`, hoặc `"Nam dược & Dưỡng sinh"`.
   - Rà soát **cờ đỏ / chống chỉ định y khoa** bắt buộc nhắc người đọc khi cần.

## Bước 2: Dựng song song 2 bản nháp để Y sỹ duyệt
Luôn tạo đồng thời 2 bản nháp với văn phong chân thành, dễ hiểu, chuẩn y khoa của **Y sỹ YHCT Bằng DY**:

1. **Bản nháp Bài Website (`websiteDraft`):**
   - Đầy đủ trường chuẩn của `articles.json`: `id` (slug tiếng Việt không dấu), `code` (ví dụ `"Chuyên Đề 14"`), `topic`, `subTopic`, `badge`, `category`, `title`, `summary`, `image` (trỏ tới đường dẫn đích sau khi duyệt như `images/<slug>.jpg` nếu có ảnh), `imageAlt`, `readingTime`, `author: "Y sỹ YHCT Bằng DY"`, `publishDate` (gợi ý khung `07:30:00+07:00` vào Thứ 3 hoặc Thứ 6 trống kế tiếp, hoặc theo yêu cầu Y sỹ), `tags`, `paragraphs` (4–5 đoạn dùng thẻ HTML `<strong>`, `<em>`, `<br>`), `citation`.
2. **Bản nháp Bài Facebook ngắn gọn (`facebookDraft`):**
   - Gồm 4 phần súc tích, dễ đọc trên điện thoại:
     - **Hook (1–2 câu):** Gợi đúng nỗi băn khoăn/triệu chứng thực tế của người bệnh.
     - **Giá trị cốt lõi (3–4 gạch đầu dòng ngắn):** Giải thích cơ chế YHCT/TĐCS dễ hiểu + gợi ý chăm sóc an toàn tại nhà.
     - **Lưu ý y khoa ngắn (1 câu):** Nhắc tránh vặn bẻ khớp / lưu ý an toàn.
     - **CTA & Link bài đầy đủ:** Mời đọc bài chuyên sâu tại `https://xn--yhct-tcs-qcb.vn/?bai-viet=<id>`, thông tin tư vấn **Mộc Tâm - Dưỡng Cốt Nhuận Bì** • **Y sỹ YHCT Bằng DY** • ĐT/Zalo **0898 765 865**, kèm 4–6 hashtag phù hợp.
3. **Lưu bản nháp & Trình bày duyệt:**
   - Ghi cả `websiteDraft` và `facebookDraft` vào `content-inbox/<slug>/draft.json` (giữ nguyên cấu trúc JSON tương thích với Mộc Tâm Content Studio) và đặt `"status": "pending_review"`.
   - Trình bày rõ ràng cả 2 bản nháp cho Y sỹ duyệt; **KHÔNG** tự ý ghi vào `articles.json` hay xuất bản khi Y sỹ chưa xác nhận duyệt.

## Bước 3: Duyệt, Gắn Watermark & Xuất bản tự động lên Website
Chỉ thực hiện khi Y sỹ xác nhận **"Duyệt"** (hoặc Y sỹ bấm duyệt trực tiếp trên Mộc Tâm Content Studio):
1. **Xử lý hình ảnh & Watermark (Bắt buộc theo `@rules` `.agents/rules/image-watermark.md`):**
   - Copy ảnh đã chọn từ `content-inbox/<slug>/assets/` sang `images/<slug>.jpg` (hoặc tên tệp đã định trong `websiteDraft.image`).
   - Chạy công cụ gắn watermark `Mộc Tâm : 0898765865`:
     `TMPDIR=/tmp swift -Xcc -fmodules-cache-path=/tmp/swift_cache scripts/watermark-images.swift`
   - Kiểm tra ảnh sau khi gắn watermark bằng `read_file` và chắc chắn `.watermark-manifest.json` đã cập nhật.
2. **Cập nhật dữ liệu & Sitemap:**
   - Thêm bài đã duyệt vào `articles.json` với `publishDate` đã thống nhất.
   - Chạy `python3 scripts/generate-sitemap.py` để cập nhật `sitemap.xml`.
   - Lưu bản Facebook hoàn chỉnh ra `content-published/<slug>/facebook-post.txt` để Y sỹ copy đăng Facebook.

## Bước 4: Kiểm tra & Đẩy lên GitHub
- Kiểm tra JSON hợp lệ (`python3 -c "import json; json.load(open('articles.json'))"`), kiểm tra hiển thị trên trình duyệt nếu có thay đổi giao diện, rồi commit (và hướng dẫn Push qua GitHub Desktop hoặc `git push` nếu đã xác thực).
