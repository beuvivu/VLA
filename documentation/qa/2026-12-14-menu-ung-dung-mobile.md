# Menu ứng dụng trên điện thoại thiếu trang mới — 14-12-2026

## Chủ dự án báo

«Giao diện menu của mobile đang thiếu menu của tính năng mới, trang mới» — sau đợt 13-12-2026 thêm
`thong-ke.html` «Tổng quan thống kê» và `du-doan-ky-toi.html` «Dự đoán kỳ tới».

## Chẩn đoán trên trang đã xuất bản

Soi trang thật trên Chromium giả lập iPhone SE, iPhone 13 và Pixel 7:

| Lối vào trên điện thoại | Ở đâu | Có hai trang mới? |
| --- | --- | --- |
| Dải nhóm + dải chi tiết | nút mũi tên đôi ở góc trái thanh trên | Có: đầu nhóm «Thống kê» và «Dự báo» |
| Tìm chức năng | biểu tượng kính lúp | Có (suy từ `SITE_NAV_SECTIONS`) |
| **Menu ứng dụng** | **ảnh đại diện ở góc phải** | **Không** |
| Cập nhật | biểu tượng chuông | Không |

Menu ứng dụng là năm mục viết cứng trong `app_shell.header_html` từ trước khi có nhóm Vietlott, Soi cầu hay hai trang
tổng hợp: Trang tổng quan, Bảng điều khiển AI/ML, Chất lượng mô hình, Toàn màn hình, Công cụ nghiên cứu. Trên điện thoại
dải nhóm ẩn sau nút mũi tên đôi, nên ảnh đại diện có nhãn «Menu ứng dụng» là chỗ người đọc bấm đầu tiên, và ở đó không có trang mới.
Mọi trang thêm vào `SITE_NAV_SECTIONS` đều trượt khỏi menu này: nó là bản sao điều hướng duy nhất không suy từ nguồn chung.

## Sửa

- Menu ứng dụng suy từ điều hướng: trang ĐẦU của mỗi nhóm (`app_shell.trang_chinh`) — Kết quả hôm nay, Tổng quan Vietlott,
  Tổng quan thống kê, Soi cầu vị trí, Dự đoán kỳ tới, Phòng nghiên cứu — cùng biểu tượng với dải chi tiết, trang đang xem
  mang `aria-current`. Nhóm mới hay đổi trang đầu nhóm thì menu tự theo.
- Nút «Tất cả chức năng» mở dải nhóm + dải chi tiết ở đúng nhóm của trang đang xem và đặt tiêu điểm vào nút nhóm ấy;
  trên điện thoại nội dung chính thành `inert` như khi bấm nút mũi tên đôi.
- «Cập nhật» thêm «Dự đoán kỳ tới» (đổi mỗi kỳ quay), giữ ba mục cũ.
- Hai menu thả xuống cao tối đa phần màn hình dưới thanh trên và cuộn được: điện thoại xoay ngang (750 × 342) trước đó cắt
  «Cập nhật» ở 395 px.
- Bảng điều khiển AI/ML và Chất lượng mô hình rời menu ứng dụng; chúng vẫn ở nhóm «Dự báo» của dải chi tiết, Chất lượng mô
  hình vẫn ở «Cập nhật».
- 44 trang `docs/` dựng lại khung bằng `scripts/web/refresh_navigation.py`.

## Kiểm trên Chromium (trang dựng lại, phục vụ cục bộ)

| Màn hình | Menu ứng dụng | Tràn ngang | «Tất cả chức năng» |
| --- | --- | --- | --- |
| iPhone SE 320 × 568 | 6 trang + 2 nút, 87 → 312 px, không cuộn | 0 | mở menu, tiêu điểm `app-tab-4` («Dự báo») |
| iPhone 13 390 × 664, sáng và tối | như trên, mục đang xem tô màu nhấn | 0 | như trên |
| iPhone 13 ngang 750 × 342 | cuộn 373/236 px, nút cuối tới được | 0 | mở menu, tiêu điểm `app-tab-2` («Thống kê») |
| iPad Mini 768 × 1024, máy tính 1440 × 900 | không cuộn | 0 | mở dải chi tiết |

Không lỗi JS trên trang nào.

## Kiểm thử

- `tests/web/test_nexlink_shell.py::test_the_app_menu_offers_the_lead_page_of_every_navigation_group` — đúng trang đầu
  mỗi nhóm, đúng nhãn, có hai trang mới, `aria-current` đúng trang, hai nút hành động.
- `tests/web/test_nexlink_shell.py::test_the_updates_menu_leads_to_the_next_draw_forecast`.
- `tests/web/test_app_shell.py::test_every_published_page_offers_the_current_app_menu` — mọi trang `docs/` mang menu hiện hành.
- `tests/frontend/navigation.test.mjs` «App menu lists the new lead pages and opens the full menu on mobile».

Đột biến:

| Đột biến | Kết quả |
| --- | --- |
| Menu viết cứng như cũ | 45 phép kiểm đỏ |
| Bỏ «Dự đoán kỳ tới» khỏi «Cập nhật» | 1 đỏ |
| Bỏ `aria-current` | 1 đỏ |
| Một trang xuất bản giữ khung cũ (`lo-gan.html`) | 1 đỏ |
| «Tất cả chức năng» không mở menu | 1 đỏ (JS) |
| Bỏ lệnh đóng menu thả xuống | sống — tương đương: chuyển tiêu điểm sang nút nhóm kích trình `focusin` đóng menu |
