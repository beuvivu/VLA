from __future__ import annotations

from html import escape

SECTION_ID = "hoi-dap"

EXAMPLE_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Miền Bắc", (
        "Kết quả XSMB hôm nay",
        "Top 10 số về nhiều nhất 30 ngày",
        "Lô gan miền Bắc",
        "Đặc Biệt 100 kỳ gần nhất",
    )),
    ("Một con số", (
        "Số 27 về bao nhiêu lần trong 6 tháng?",
        "So sánh 27 và 72",
        "Cặp số hay về cùng nhau 90 ngày",
    )),
    ("Miền Trung · Miền Nam", (
        "Kết quả XSMN hôm nay",
        "Lô gan miền Trung 60 kỳ",
    )),
    ("Vietlott", (
        "Mega 6/45 100 kỳ gần nhất",
        "Xác suất trúng Power 6/55",
    )),
    ("Tổng hợp", (
        "Báo cáo hôm nay",
        "So sánh tháng này với tháng trước",
    )),
)

GREETING = (
    "Hỏi bằng tiếng Việt, có dấu hay không dấu đều được, về kết quả và thống kê XSMB, XSMT, XSMN, Mega 6/45, "
    "Power 6/55, Lotto 5/35. Khung nhớ câu trước: hỏi tiếp «còn 90 ngày thì sao?» là đổi khoảng thời gian, "
    "giữ nguyên loại xổ số."
)
NOT_A_FORECAST = "Đây là thống kê các kỳ đã quay, không phải dự đoán: tần suất quá khứ không phải xác suất kỳ tới."


def _chips(examples: tuple[str, ...]) -> str:
    return "".join(
        f'<button type="button" class="app-chat-chip" data-app-chat-ask="{escape(text)}">{escape(text)}</button>'
        for text in examples
    )


def render_chat_section() -> str:
    groups = "".join(
        f'<div class="app-chat-group"><h4>{escape(title)}</h4><div class="app-chat-chips">{_chips(examples)}</div></div>'
        for title, examples in EXAMPLE_GROUPS
    )
    return f"""
      <section id="{SECTION_ID}" class="section">
        <div class="section-title">
          <div>
            <div class="section-kicker">Hỏi đáp · Thống kê</div>
            <h2>Hỏi số liệu</h2>
            <p>Đặt câu hỏi như khi nhắn tin. Mỗi câu trả lời là phép tính trên sổ kết quả đã lưu, kèm mức kỳ vọng của kỳ quay công bằng.</p>
          </div>
        </div>
        <div id="app-chat" class="app-chat" data-app-chat-box>
          <div class="app-chat-toolbar">
            <div class="app-chat-heading"><span class="app-chat-eyebrow">TÍNH TRÊN MÁY BẠN · KHÔNG DỰ ĐOÁN</span>
              <h3 id="app-chat-heading">Trợ lý số liệu</h3>
              <p id="app-chat-status" class="app-chat-status" role="status" aria-live="polite">Sổ kết quả được tải khi bạn bắt đầu hỏi.</p></div>
            <div class="app-chat-controls">
              <button type="button" id="app-chat-reset" class="app-chat-reset">Cuộc hỏi mới</button>
            </div>
          </div>
          <div class="app-chat-layout">
            <div class="app-chat-main">
              <div id="app-chat-log" class="app-chat-log" role="log" aria-live="polite" aria-relevant="additions" aria-labelledby="app-chat-heading" tabindex="0">
                <div class="app-chat-msg is-bot app-chat-greeting"><p>{escape(GREETING)}</p><p class="app-chat-note">{escape(NOT_A_FORECAST)}</p></div>
              </div>
              <form id="app-chat-form" class="app-chat-form" novalidate>
                <label class="app-sr" for="app-chat-input">Câu hỏi</label>
                <input type="text" id="app-chat-input" class="app-chat-input" name="q" autocomplete="off" maxlength="300" placeholder="Ví dụ: số 27 về bao nhiêu lần trong 6 tháng?" />
                <button type="submit" class="app-chat-send">Gửi</button>
              </form>
            </div>
            <aside class="app-chat-side" aria-label="Câu hỏi mẫu">
              <span class="app-chat-eyebrow">CÂU HỎI MẪU</span>
              {groups}
              <div class="app-chat-guide">
                <h4>Cách đọc câu trả lời</h4>
                <p>Lần về luôn đi cùng kỳ vọng và khoảng 95% khi kỳ quay công bằng. «Khác ngẫu nhiên» chỉ khi p sau hiệu chỉnh Holm dưới 5%.</p>
                <p>Bảng nào cũng tải về được dạng CSV.</p>
              </div>
            </aside>
          </div>
        </div>
      </section>
"""
