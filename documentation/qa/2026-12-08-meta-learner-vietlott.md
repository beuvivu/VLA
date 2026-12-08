# Lớp meta của hệ ba tác tử Vietlott — hỗn hợp Bayes fixed-share (08-12-2026)

Theo yêu cầu «nâng cấp chuyên sâu thuật toán cho hệ thống Vietlott, tối ưu logic và thống kê, nâng cao hệ thống tự học
và phán đoán». Tài liệu ghi lỗi tìm được, thuật toán thay thế, số đo trước/sau và hệ quả vận hành.

## 1. Lỗi: lớp meta không học được rằng ba tác tử là nhiễu

Hệ ba tác tử (`vlm.multi_agent`: thống kê, Bayes/Markov/đồ thị, neural) là một chuyên gia trong hỗn hợp ML của bộ số
chính Mega, Power, Lotto. Lớp meta (`MetaLearner`) trộn ba tác tử với phân phối nền bằng Hedge:

- tốc độ học η = 0,3, chiết khấu 0,98 mỗi kỳ (trí nhớ hiệu dụng khoảng 50 kỳ), sàn 0,03;
- nhiệt độ chọn theo argmin tổn thất chiết khấu trên lưới (1, 2, 4).

Ba chỗ hỏng, đo trên 1 000 kỳ gần nhất:

1. **Không tích được bằng chứng.** Chênh log-loss giữa các tác tử chỉ khoảng 0,005 nat mỗi kỳ. Nhân với η = 0,3 và trí nhớ
   50 kỳ thì trọng số gần như không dịch chuyển: 25 / 24 / 20 / 30% sau 1 000 kỳ, trên cả Mega, Power, Lotto.
2. **Sàn 0,03 là một khoản thuế cố định.** Mỗi tác tử luôn giữ ít nhất 0,75% trọng số dù thua mọi kỳ.
3. **Lưới nhiệt độ bị chạm trần.** Nhiệt độ dừng ở 4,0, mốc lớn nhất của lưới, trên cả ba sản phẩm. Các tác tử quá tự tin,
   và lưới không cho làm phẳng thêm.

Hệ quả: nhóm này thua luật đều 2,84 / 3,04 / 1,55 log₁₀ (Mega / Power / Lotto) trên 1 000 kỳ.

## 2. Thuật toán mới (chính sách meta 2)

Mỗi cặp (tác tử × nhiệt độ) là một chuyên gia con, với 7 mức nhiệt độ T ∈ {1, 2, 4, 8, 16, 32, 64}. Tổng cộng có
3 × 7 = 21 chuyên gia con, cộng thêm phân phối nền. Trộn bằng hỗn hợp Bayes (η = 1, tốc độ khả trộn của log-loss) có
fixed-share:

- trọng số ban đầu: phân phối nền ½, 21 chuyên gia con chia đều ½ còn lại;
- sau mỗi kỳ: hậu nghiệm ∝ trọng số đã khoá × P(kết quả); rồi w ← (1 − 2·10⁻⁴)·hậu nghiệm + 2·10⁻⁴·trọng số ban đầu;
- trọng số dùng để chấm là trọng số đã khoá trong dự báo trước kỳ (`pending['weights']`), nên e-value vẫn là
  martingale dưới giả thuyết máy công bằng.

**Cận tất định** (`meta.fixed_share_bound`), đúng với MỌI dãy kết quả: sau T kỳ, tổng log-loss của nhóm không vượt
log-loss của phân phối nền quá ln 2 + (T − 1)·(−ln(1 − 2·10⁻⁴)) nat. Với 1 000 kỳ, cận này là 0,388 log₁₀.

Nhiệt độ in trên trang là **nhiệt độ hiệu dụng**: trung bình nhân của các mức T, gia trọng theo hậu nghiệm. Trọng số
in trên trang là tổng hậu nghiệm của từng tác tử qua mọi mức nhiệt độ.

## 3. Số đo

Thước đo: tổng log-likelihood so với phân phối nền (log₁₀; âm là kém nền). Chạy trên 1 000 kỳ gần nhất của bản sao
lịch sử đi kèm engine, hạt giống 20261003.

| Dữ liệu | Bản cũ | η = 1, không quên | Bản mới (chính sách 2) | Cận của bản mới |
|---|---:|---:|---:|---:|
| Mega 6/45 | −2,843 | −1,074 | **−0,190** | 0,388 |
| Power 6/55 | −3,041 | −1,145 | **−0,221** | 0,388 |
| Lotto 5/35 (bộ chính) | −1,552 | −0,796 | **−0,038** | 0,381 |
| Mô phỏng công bằng 6/45 | −2,567 | −1,098 | **−0,161** | 0,388 |
| Mô phỏng lệch (5 số × 1,5) | +5,110 | +6,108 | **+6,189** | — |

- Trên dữ liệu công bằng, bản mới thua ít hơn khoảng 15 lần.
- Trên dữ liệu có lệch cài sẵn, bản mới bắt được nhiều tín hiệu hơn: 99% trọng số dồn về hai tác tử đọc được độ lệch,
  nhiệt độ hiệu dụng 2,2.
- Trọng số sau 1 000 kỳ thật: phân phối nền 74% (Mega), 78% (Power), 54% (Lotto); nhiệt độ hiệu dụng 21–33.

Trong hỗn hợp ML đầy đủ (`MLForecaster`, cấu hình production, 968 kỳ chấm hồi cứu), log-loss trung bình của chuyên gia
`multi_agent` trừ log-loss của phân phối nền:

| | Bản cũ | Bản mới |
|---|---:|---:|
| Mega | +0,00580 nat/kỳ | +0,00036 |
| Power | +0,00391 | −0,00001 |
| Lotto | +0,00242 | −0,00008 |

Lãi/lỗ trung bình của cả hỗn hợp ML (nat/kỳ):

| | Bản cũ | Bản mới |
|---|---:|---:|
| Mega | −0,00069 | −0,00057 |
| Power | −0,00048 | −0,00039 |

Chi phí: hệ ba tác tử chạy 1 000 kỳ hết khoảng 20 giây, gồm cả bước dự báo mỗi kỳ. Phân phối của các chuyên gia con được
dùng lại giữa bước dự báo và bước chấm, và bước dự báo không tính biên xác suất thừa. Lượt dựng lại đầy đủ một sản phẩm
(1 000 kỳ) chậm hơn khoảng 7 giây; lượt hằng ngày chỉ học một kỳ.

## 4. Không đổi

- Dự báo kết quả quay vẫn không có gì vượt ngẫu nhiên: các con số trên chỉ cho thấy hệ thống **bớt thua** luật đều khi
  không có tín hiệu, và bắt tín hiệu tốt hơn khi có.
- Engine `vietlott_engine.forecast` (e-value theo sản phẩm, chuyên gia nghiêng) không đổi hành vi. Dấu vân tay engine của
  nghiên cứu học chuyển giao Max 3D vẫn là `6567ace8e8610226`, nên sổ tiến cứu ấy vẫn ghi tiếp.
- Chọn số khi hoà điểm (`engine.top_k`): trước đây `argpartition` chọn một số tuỳ ý trong nhóm hoà. Nay sắp xếp ổn định
  chọn số nhỏ nhất, nên cùng dữ liệu cho cùng bộ số trên mọi máy. Việc này chỉ ảnh hưởng điểm trùng mô tả; xác suất và
  e-value không đổi.

## 5. Hệ quả vận hành

- **Mã chính sách live của Mega, Power, Lotto đổi.** Mã mới có thêm đuôi `-meta-v2`. Bằng chứng live của chính sách cũ
  không chuyển sang chính sách mới, vì đây là một mô hình khác:
  - Lotto bắt đầu lại từ 0 (đã có 70 kỳ live);
  - Mega và Power bắt đầu lại từ 0 (mỗi bên khoảng 15 kỳ).
- **Max 3D và Max 3D Pro giữ nguyên mã chính sách** (`7dbe0994…`) và bằng chứng live, vì hai sản phẩm này không có hệ
  ba tác tử.
- **Checkpoint ML cũ của ba sản phẩm có bộ số bị từ chối rõ ràng** («older policy»). `refresh_snapshot` đổi tên chúng
  thành `.invalid` và dựng lại từ 1 000 kỳ gần nhất, kèm cảnh báo `checkpoint_recovered`.
- **Dự báo đang chờ của chính sách cũ (tối đa một kỳ mỗi sản phẩm) được chấm nhưng không tính vào bằng chứng live.**
  - Sổ `ml-ledger.jsonl` chỉ giữ một dòng phát hành cho mỗi (sản phẩm, kỳ, mã băm lịch sử). Vì vậy mô hình dựng lại nhận
    lại đúng dự báo đã ghi trước kỳ quay, kể cả mã chính sách cũ trong đó, và không ghi dòng phát hành mới.
  - Khi kỳ ấy có kết quả, dự báo được chấm và dòng chấm vẫn vào sổ. Dòng ấy mang `counts_toward_live: false` vì
    `model_policy` của nó khác mã chính sách hiện tại, nên không cộng vào e-value live của chính sách mới.
  - Từ kỳ sau, dự báo mang mã chính sách mới.
  - Khi gộp ngày 08-12-2026, ba dự báo như thế đang chờ: kỳ 1600 của Mega, 1435 của Power và 1057 của Lotto.
- **CSDL của engine độc lập `vlm.multi_agent`** đổi lược đồ 1 → 2. CSDL cũ báo `Unsupported checkpoint schema`.
- `multi-agent-summary.json` có thêm `meta_policy`, `log10_gain_vs_uniform` và `log10_loss_bound_vs_uniform`. Trang
  Vietlott in hai số sau ngay khi tệp có chúng.

## 6. Phép kiểm

Mỗi phép kiểm đều được thử đột biến, và đỏ đúng khi phần nó canh bị đảo:

| Phép kiểm | Đột biến làm nó đỏ |
|---|---|
| `test_slots_are_scored_and_updated_from_the_frozen_forecast` | η = 0,3; bỏ fixed-share |
| `test_the_mixture_never_loses_more_than_its_bound_to_the_uniform_law` | trọng số ban đầu của nền 1/22 |
| `test_an_overconfident_agent_is_tempered_instead_of_discarded` | chỉ giữ T = 1 |
| `test_a_correct_agent_takes_the_weight_and_the_e_value_grows` | — |
| `test_only_products_with_the_nested_group_change_their_live_policy` | bỏ đuôi `-meta-v2` |
| `test_a_checkpoint_from_the_retired_meta_policy_is_refused_and_rebuilt` | chấp nhận checkpoint cũ |
| `test_a_pending_issue_of_the_retired_policy_is_reused_scored_and_kept_out_of_live_evidence` | không nhận lại dự báo đã ghi trong sổ; tính dự báo của chính sách cũ vào bằng chứng live |
| `test_tied_scores_pick_the_lowest_numbers_on_every_machine` | `argpartition` |
| `test_the_section_prints_the_measured_gain_and_the_design_bound_only_when_reported` | đảo «hơn/kém» |
