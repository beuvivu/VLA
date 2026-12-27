# Bot thống kê Telegram — read model và công cụ tính toán (Phase 2)

Ngày 27-12-2026. Báo cáo Data Audit và kiến trúc (Phase 1) nằm trong tài liệu dự án «Data Audit và kiến trúc bot
Telegram phân tích xổ số». Tệp này ghi phần đã có trong kho: gói `src/chatbot/`.

## Nguyên tắc

- Sổ chuẩn trong git (`data/xsmb.csv`, `data/regions/*.csv`, `vietlott/data/seed`, `vietlott/data/results/results.jsonl`)
  vẫn là nguồn duy nhất. Read model là một tệp SQLite dựng lại hoàn toàn từ chúng; xoá tệp rồi dựng lại là rollback.
  Không có đường ghi ngược vào sổ chuẩn.
- Mọi con số bot nói ra đến từ một công cụ trong `chatbot.tools`. LLM (Phase 4) chỉ chọn công cụ và tham số; không có
  công cụ SQL tự do, tham số đi qua mô hình Pydantic cấm khoá lạ, read model mở `mode=ro`.
- Mức nền lấy từ `core.xsmb_domain` (XSMB) và `core.regional_domain` (một đài miền Trung/Nam). Mỗi bảng tần suất in kỳ
  vọng, khoảng 95% của kỳ quay công bằng, p hai phía và p Holm trên 100 số, để «số nóng» không bị đọc như xác suất kỳ sau.
- Gan và chu kỳ đếm theo KỲ QUAY (`draw_index`), không theo ngày lịch: quanh Tết hai đơn vị lệch bốn ngày.

## Dựng read model

    PYTHONPATH=src python src/chatbot/read_model.py --out /đường/dẫn/bot.sqlite

Trên kho ngày 27-12-2026: khoảng 3,5 s, 23 MB, 4 308 kỳ XSMB, 1 402 kỳ đài XSMN, 1 083 kỳ đài XSMT, 1 606 kỳ Mega 6/45,
1 442 kỳ Power 6/55, 1 092 kỳ Lotto 5/35. Lệnh cần gói engine Vietlott (`pip install -e vietlott`) vì kỳ Vietlott được
kiểm bằng `vlm.database.schema.DrawRecord`. Dựng hỏng thì tệp cũ giữ nguyên (ghi vào tệp tạm rồi `os.replace`).

Bảng: `draw`, `prize_result`, `vietlott_numbers`, `vietlott_prize`, `number_ref`, `build_info` (commit nguồn, ngày dữ
liệu cuối, cảnh báo). Kỳ Vietlott gộp theo luật của trang Vietlott: hạt giống chính thức thắng bản sao; hai nguồn cùng
hạng thì bản ghi sau thắng; `exclusions.json` loại kỳ chưa xác nhận; `corrections.json` chỉ sửa kỳ không mang nhãn chính
thức. Keno, Bingo18, Max 3D chưa vào read model (xem báo cáo Phase 1 về chất lượng hai sổ nhanh).

## Công cụ

| Công cụ | Trả lời |
| --- | --- |
| `get_results` | Bảng giải của một ngày (XSMB/XSMT/XSMN); ngày nghỉ Tết được nói rõ |
| `frequency_rank`, `frequency_table` | Số kỳ về, số nháy, kỳ vọng, khoảng 95%, p, p Holm |
| `absence_rank` | Gan hiện tại, gan cực đại, chu kỳ trung bình/trung vị/ngắn nhất, xác suất gan như thế khi quay công bằng |
| `number_profile` | Hồ sơ 1–10 số, giải đã về, hai số thì thêm số kỳ cùng về |
| `head_tail` | Phân bố đầu, đuôi; p χ² (xấp xỉ) |
| `pair_cooccurrence` | Cặp cùng về, so với cặp may nhất của kỳ quay công bằng (`pair_chance_maximum`) |
| `special_stats` | Hai số cuối Đặc Biệt: về nhiều, đầu, đuôi, lâu chưa về, kỳ gần nhất |
| `compare_periods` | Hai khoảng rời nhau, Fisher chính xác, Holm |
| `vietlott_results`, `vietlott_frequency`, `vietlott_odds` | Kết quả, tần suất (số đặc biệt Power tách riêng), chẵn/lẻ và thấp/cao so với siêu bội, xác suất từng hạng từ `GameSpec` |

Khoảng thời gian: `draws` (N kỳ gần nhất), `days` (N ngày lịch tính cả ngày cuối), `start`, `end`. Không nói khoảng thì
mặc định 30 kỳ và câu trả lời ghi `defaults`. Miền Trung/Nam không chọn đài thì đơn vị là «kỳ đài».

## Kiểm chứng

`tests/chatbot/`: 64 phép kiểm trên một kho dựng sẵn (`tests/chatbot_helpers.py`, có số nóng và số gan cài sẵn) và một
phép so trên kho thật (tần suất toàn sổ trùng `data/xsmb-sparse.csv`, mã kỳ Vietlott liền mạch). Thử đột biến 14 chỗ
(luật hạng nguồn, đính chính, loại kỳ, chỉ-đọc, gộp giải thưởng, cửa sổ ngày, công thức gan, kiểm chồng khoảng, thứ tự
cặp, kỳ so với nháy, số đặc biệt Power, ghi mặc định, cấm khoá lạ): cả 14 làm bộ kiểm đỏ.

## Việc tiếp theo

Cửa sổ hỏi đáp trên trang home (chủ dự án chọn thay Telegram, 27-12-2026): `2026-12-27-cua-so-hoi-dap-trang-home.md`.
Phase 3: Telegram không LLM (lệnh, bộ hiểu câu theo mẫu, xuất CSV/Excel, danh sách người dùng, giới hạn tốc độ, nhật ký).
Phase 4: vòng tool-use với LLM và bộ kiểm mọi con số trong câu trả lời phải có trong kết quả công cụ.
