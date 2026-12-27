# Cửa sổ hỏi đáp thống kê trên trang home — 27-12-2026

Chủ dự án hỏi có thể thay bot Telegram bằng một cửa sổ chat ngay trên trang home không, rồi chọn hướng «chat trên home,
chưa dùng LLM». Cửa sổ chạy hoàn toàn trong trình duyệt: không máy chủ, không khoá, không chi phí. Nó dùng lại thiết kế
của bot (`2026-12-27-bot-thong-ke-telegram.md`): 12 phép tính của `chatbot.analytics` và luật gộp kỳ của `chatbot.read_model`.

## Ba phần

| Phần | Tệp | Việc |
|---|---|---|
| Dữ liệu | `src/chatbot/web_data.py` → `docs/assets/chat-traditional.json`; `src/chatbot/web_vietlott.py` → `docs/assets/chat-vietlott.json` | Sổ XSMB/XSMT/XSMN (mỗi kỳ một chuỗi chữ số theo bố cục giải, đài phát hành XSMB, ngày nghỉ Tết) và Mega/Power/Lotto 5/35 (số, số đặc biệt, giải thưởng, xác suất từng hạng từ `GameSpec`). Không mang nhãn nguồn, giờ dựng hay mã commit, nên chạy lại trên cùng dữ liệu ra cùng tệp. |
| Bộ tính | `src/web/assets/chat-engine.js` | Bản JS của 12 phép tính, cùng tên kết quả, cùng thứ tự xếp hạng và cùng cách làm tròn của Python (`round` nửa chẵn trên giá trị nhị phân thật). |
| Hiểu câu và giao diện | `src/web/assets/chat-parser.js`, `src/web/assets/home-chat.js`, `src/web/templates/home_chat.css` | Câu tiếng Việt (có dấu hoặc không) → một hoặc vài phép tính; nhớ ngữ cảnh; vẽ bảng bằng `createElement` + `textContent`, nút tải CSV. |

`build_landing_page` ghi tệp truyền thống mỗi lần dựng trang home (pipeline và chặng `publish-results`).
`build_vietlott_results` ghi tệp Vietlott trong `vietlott-results.yml`, nơi engine đã được cài. Kết quả miền vào tệp ở lượt
pipeline XSMB kế tiếp. `page_output.attach_chat` gắn một stylesheet và ba script `defer` vào `<head>` của `index.html`, chỉ trang
ấy; gắn lại không đổi gì.

Từ 27-12-2026 (yêu cầu của chủ dự án: «cửa sổ chat ngay tại trang home bên dưới mục Lịch Vạn Niên, UI/UX tương tự style hiện
có») khung là mục `#hoi-dap` của trang home, ngay sau `#db-tuan-thang`, chứ không còn là nút nổi ở góc màn hình. Bộ khung HTML
dựng bằng Python (`src/web/home_chat.py`, gọi từ `build_landing_page`), cùng hình học với thẻ Lịch vạn niên: thanh tiêu đề,
vùng hỏi đáp bên trái, cột câu hỏi mẫu 304 px bên phải trên nền `--ui-surface-2`. Trên màn hẹp, câu hỏi mẫu thành một dải cuộn
ngang phía trên khung. Script chỉ gắn hành vi vào khung có sẵn (`[data-app-chat-box]`, khác thuộc tính `data-app-chat` của các
thẻ trong `<head>`). Nút nổi bị bỏ: nó từng che mục cuối của menu bên, và mục `#hoi-dap` đã có trong tìm kiếm toàn ứng dụng
(`LANDING_SECTIONS`). Dữ liệu (khoảng 340 kB nén) tải khi khung sắp vào màn hình hoặc khi ô hỏi nhận tiêu điểm, đúng một lần;
tệp Vietlott (khoảng 130 kB nén) chỉ tải ở câu hỏi Vietlott đầu tiên.

## Hiểu câu

Bộ hiểu câu theo mẫu nhận biết: loại xổ số (XSMB/XSMT/XSMN, tên đài, Mega/Power/Lotto), ngày (`dd/mm[/yyyy]`, hôm nay, hôm
qua), khoảng (N kỳ, N ngày/tuần/tháng/năm, tháng này, tháng trước, tháng M, năm YYYY, từ … đến …, toàn bộ lịch sử), số cần
hỏi, số dòng (top N) và loại thống kê. Câu hỏi tiếp chỉ đổi phần được nhắc: «còn 90 ngày thì sao?» chạy lại phép trước với
khoảng mới; «phân tích riêng 27 và 72» giữ loại xổ số và khoảng đã chọn. Không nói khoảng thì mặc định 30 kỳ và câu trả lời ghi
rõ. «gần nhất» không bị đọc là lô gan; «để» không bị đọc là «đề» (so trên chữ có dấu).

Câu xin dự đoán («ngày mai về số gì», «nên đánh con nào») không nhận con số nào: cửa sổ nói nó chỉ thống kê kỳ đã quay và chỉ
sang trang Dự đoán kỳ tới, nơi các danh sách và thành tích đo được của chúng được in từ số đo. Mọi bảng tần suất in mức nền,
khoảng 95% của kỳ quay công bằng và p sau Holm; lô gan in xác suất để ít nhất một trong 100 số gan như thế; cặp số in cặp may
nhất của kỳ quay công bằng.

## Kiểm chứng

- `tests/frontend/chat-engine.test.mjs`: mỗi phép tính của bản JS được so từng trường với `chatbot.tools.dispatch` trên kho
  dựng sẵn (40 ca, có cả câu bị từ chối) và trên sổ thật (22 ca: toàn sổ, theo đài, hai giai đoạn, Vietlott 5 000 kỳ). Số
  nguyên và chuỗi phải trùng hẳn; số thực lệch không quá 10⁻⁶ (p đã làm tròn 6 chữ số). Làm tròn được so với `round` của
  Python trên 9 654 cặp giá trị.
- p Fisher hai phía của `compare_periods` nay là một định nghĩa viết tay ở cả hai bên (`analytics.fisher_two_sided`, sai số
  tương đối 10⁻⁷ cho bảng hoà), khớp `scipy.stats.fisher_exact` tới 10⁻¹², vì cách SciPy cắt bảng hoà phụ thuộc nhiễu dấu phẩy
  động.
- `tests/frontend/chat-parser.test.mjs`: các câu mẫu của yêu cầu, chuỗi hỏi tiếp, câu xin dự đoán, câu lạ.
- `tests/frontend/home-chat.test.mjs`: khung lấy từ trình dựng Python; tải dữ liệu đúng một lần, bảng trùng thứ hạng của bộ tính,
  mọi câu hỏi mẫu ra câu trả lời có số trên sổ đã xuất bản, «Cuộc hỏi mới» quên ngữ cảnh, ngày chưa có thì hiện kỳ mới nhất,
  chữ người dùng gõ là chữ, tải hỏng thì báo và tải lại.
- `tests/chatbot/test_chatbot_web_data.py`: từng ô của tệp trình duyệt trùng read model, tệp không mang tên nguồn, ghi hai lần
  ra cùng byte, chỉ trang home có cửa sổ.
- Thử đột biến 23 chỗ (Holm, gan dài nhất, thứ tự hoà, cửa sổ ngày, làm tròn nửa chẵn, biên Fisher, tổ hợp trùng trên toàn sổ,
  số đặc biệt, «gần nhất» không phải gan, «đề», năm của ngày không ghi năm, giữ khoảng khi hỏi tiếp, tải một lần, Esc, kỳ chưa có,
  thứ tự kỳ, thứ tự giải, gắn lại không đổi trang khác): 22 làm bộ kiểm đỏ. Chỗ còn lại (`>=` thành `>` khi tìm mép dải cặp may
  nhất) chỉ khác khi một số thực trùng đúng ln 0,05 hoặc ln 0,95, nên là đột biến tương đương.

Tệp truyền thống chỉ cần thư viện của `requirements.txt` (`chatbot.ledgers` đọc sổ, không chạm engine Vietlott), vì chặng
`publish-results` không cài engine; phần Vietlott ở mô-đun riêng để `test_every_workflow_installs_what_its_python_scripts_import`
giữ được ranh giới ấy.

## Việc tiếp theo

Gắn LLM sau này đi qua Cloudflare Worker sẵn có: khoá đặt làm secret của Worker do chủ dự án tự đặt, LLM chỉ chuyển câu hỏi
thành tên phép tính và tham số, trình duyệt vẫn tính mọi con số; Worker cần giới hạn lượt mỗi người và trần chi phí mỗi ngày.
