from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import NotRequired, TypedDict

import pandas as pd

from core.paths import REPO_ROOT
from core.xsmb_domain import LOTO_BASELINE_RATE, PAIR_COOCCURRENCE_RATE
from web.web_security import json_for_html_script

ROOT = REPO_ROOT
SCHEMA_VERSION = 1
LOTO_BASE = f"{100 * LOTO_BASELINE_RATE:.2f}".replace(".", ",")
PAIR_BASE = f"{100 * PAIR_COOCCURRENCE_RATE:.2f}".replace(".", ",")


class Source(TypedDict):
    title: str
    snippet: str
    url: NotRequired[str]
    page: NotRequired[int]


class ReasoningTrace(TypedDict):
    steps: list[str]
    confidenceScore: NotRequired[float]


class Evidence(TypedDict):
    sources: list[Source]
    reasoningTrace: ReasoningTrace


class Section(Evidence):

    title: str
    match: NotRequired[str]
    heading: NotRequired[str]


def _ngay(value: str) -> str:
    parts = str(value)[:10].split("-")
    return "-".join(reversed(parts)) if len(parts) == 3 else str(value)


def _so(n: int) -> str:
    return f"{n:,}".replace(",", " ")


@lru_cache(maxsize=4)
def facts(data_dir: str) -> dict[str, str]:
    base = Path(data_dir)
    out: dict[str, str] = {}
    draws = base / "xsmb.csv"
    if draws.exists():
        dates = pd.read_csv(draws, usecols=["date"])["date"].astype(str).sort_values(kind="stable")
        if len(dates):
            out.update(draws=_so(len(dates)), first=_ngay(dates.iloc[0]), last=_ngay(dates.iloc[-1]))
    predicted = sorted((base / "forecast" / "predict").glob("predict_next_loto_all_*.csv"))
    if predicted:
        out["target"] = _ngay(predicted[-1].stem.rsplit("_", 1)[-1])
    from ensemble.ensemble_utils import weights_provenance

    spec = weights_provenance(base, "loto")
    if spec.get("window_days") and spec.get("half_life_days"):
        out.update(weight_window=str(spec["window_days"]), weight_half_life=str(spec["half_life_days"]))
    quality = base / "evaluation" / "model_quality" / "report.json"
    if quality.exists():
        try:
            covers = json.loads(quality.read_text(encoding="utf-8")).get("covers_through")
        except ValueError:
            covers = None
        if covers:
            out["quality_through"] = _ngay(str(covers))
    return out


def _ket_qua(f: dict[str, str]) -> Source:
    scope = (
        f"{f['draws']} kỳ quay, {f['first']} → {f['last']}. " if "draws" in f else ""
    )
    return {
        "title": "Sổ kết quả XSMB đã lưu",
        "snippet": scope + "Mỗi kỳ 27 giải, từ Đặc Biệt (5 chữ số) đến giải bảy (2 chữ số).",
        "url": "so-ket-qua-truyen-thong.html",
    }


_LOTO: Source = {
    "title": "Quy ước LOTO",
    "snippet": "LOTO của một kỳ là hai chữ số cuối của cả 27 giải; một số về k lần trong kỳ là k nháy.",
}

_DAC_BIET: Source = {
    "title": "Quy ước Đặc Biệt",
    "snippet": "Đặc Biệt là giải 5 chữ số; số Đặc Biệt hai chữ số là hai chữ số cuối của giải ấy.",
}


def _du_bao(f: dict[str, str]) -> Source:
    target = f" cho kỳ {f['target']}" if "target" in f else ""
    return {
        "title": "Dự báo đã công bố trước kỳ quay",
        "snippet": (
            f"Vector xác suất 100 số{target}: tổ hợp các thành phần ML, cầu, thống kê và hai "
            "nhánh đường đi, chốt mức (LOTO: tổng bằng số con khác nhau kỳ vọng mỗi kỳ; "
            "Đặc Biệt: tổng bằng 1), rồi hiệu chỉnh."
        ),
        "url": "dashboard.html",
    }


def _cham(f: dict[str, str]) -> Source:
    through = f" Số liệu đến {f['quality_through']}." if "quality_through" in f else ""
    return {
        "title": "Sổ chấm kỹ năng ngoài mẫu",
        "snippet": (
            "Chấm chính vector xác suất đã công bố với kết quả thật, so với dự báo hằng số "
            "(Đặc Biệt 1/100, LOTO theo tần suất các kỳ trước)." + through
        ),
        "url": "model-quality.html",
    }


def _ml(mode: str = "loto") -> Source:
    return {
        "title": "Mô hình ML thành phần",
        "snippet": (
            "Cây tăng cường có hiệu chỉnh Platt, học lại theo cửa sổ 2 000 ngày gần nhất; "
            "không có kỹ năng thẩm định thì xác suất co hẳn về tỉ lệ nền."
        ),
        "url": f"dashboard.html#app-dash-ml-{mode}",
    }


def _trong_so(f: dict[str, str]) -> Source:
    window = (
        f"Học trên cửa sổ {f['weight_window']} ngày gần nhất, nửa chu kỳ phân rã {f['weight_half_life']} ngày; "
        if "weight_window" in f else ""
    )
    return {
        "title": "Trọng số tổ hợp và hiệu chỉnh đã lưu",
        "snippet": window + "khối học trọng số và khối hiệu chỉnh tách theo thời gian, không chồng nhau.",
        "url": "dashboard.html",
    }


_LICH: Source = {
    "title": "Bộ tính lịch âm dương Việt Nam",
    "snippet": (
        "Chạy trong trình duyệt theo giờ Việt Nam (UTC+7), từ năm 1900 đến 2099. Mỗi đại lượng có công "
        "thức riêng: ngày âm theo điểm sóc (Meeus, chương 49); tháng nhuận là tháng không chứa trung khí, "
        "tính theo kinh độ Mặt Trời; tiết khí cũng theo kinh độ Mặt Trời; can chi ngày theo số ngày "
        "Julius, can chi tháng và năm theo tháng và năm âm; giờ hoàng đạo theo địa chi của ngày."
    ),
}

_MO_PHONG_RUI_RO: Source = {
    "title": "Mô phỏng kỳ kế tiếp",
    "snippet": "10 000 kỳ giả lập, mỗi kỳ 27 giải rút đều trong 00–99; so nhóm số đang công bố với kết cục giả lập.",
}

_CAU: Source = {
    "title": "Bộ dò cầu vị trí",
    "snippet": (
        "107 vị trí chữ số trên bảng kết quả (Đặc Biệt 0–4 … giải bảy 99–106); một cầu ghép "
        "chữ số ở hai vị trí và chạy theo kỳ quay."
    ),
    "url": "soi-cau-vi-tri.html",
}

_NULL: Source = {
    "title": "Phân phối null 10 000 lịch sử ngẫu nhiên",
    "snippet": (
        "Mô phỏng lịch sử cùng độ dài để biết tín hiệu mạnh nhất của một chuỗi hoàn toàn "
        "ngẫu nhiên lớn tới đâu."
    ),
    "url": "do-tin-cay.html",
}

_LIVE: Source = {
    "title": "Bảng kết quả đang quay",
    "snippet": (
        "Cập nhật từng giải trong phiên quay; giải chưa chốt có thể còn đổi cho tới khi "
        "phiên kết thúc và kết quả được lưu vào sổ."
    ),
}

_SO_PHONG_DOAN: Source = {
    "title": "Sổ phỏng đoán của kỳ tới",
    "snippet": (
        "Mọi danh sách số các trang công bố cho kỳ tới, chụp trước giờ khoá 18:10 giờ Việt Nam; mỗi mục "
        "mang luật trúng của trang liệt kê nó và xác suất chọn bừa của đúng sự kiện ấy."
    ),
    "url": "live.html",
}

_THANH_TICH: Source = {
    "title": "Thành tích các danh sách qua các kỳ đã quay",
    "snippet": (
        "Số mục trúng của từng danh sách so với chọn bừa, chấm theo kỳ trên 20 000 kỳ quay công bằng mô "
        "phỏng; p hai phía, hiệu chỉnh Holm trên mọi danh sách."
    ),
    "url": "live.html",
}

_MO_PHONG: Source = {
    "title": "Bảng mô phỏng và sổ nhật ký của nó",
    "snippet": (
        "Hai chữ số cuối rút ngẫu nhiên theo xác suất mô hình, phần đầu là số ngẫu nhiên; "
        "mỗi kỳ bảng hiện trước 18:10 được ghi lại và chấm với kết quả thật."
    ),
}

_CAU_KEO: Source = {
    "title": "Mô hình cầu-kèo AI/ML",
    "snippet": (
        "Cây tăng cường hiệu chỉnh Platt học trên cặp (kỳ t, số) → số ấy có về ở kỳ t + 1, "
        "kèm các tín hiệu cầu, xác suất có điều kiện, tần suất và gan tính từ các kỳ trước."
    ),
    "url": "index.html#backtest",
}

_DIA_CHI_DA_GOP: Source = {
    "title": "Bảng địa chỉ trang đã gộp",
    "snippet": "Mỗi địa chỉ cũ của trang đã gộp hoặc gỡ ứng với đúng một trang mới giữ nội dung ấy.",
    "url": "index.html",
}

_GHI_CHU_DU_BAO = (
    "Kỳ quay đã kiểm là ngẫu nhiên: kỹ năng ngoài mẫu đo được nằm quanh 0, nên xác suất "
    "này không cao hơn đáng kể mức nền."
)
_GHI_CHU_CAU_KEO = (
    "Kỳ quay đã kiểm là ngẫu nhiên: chưa có phép đo nào cho thấy số xếp đầu bảng Cầu Kèo "
    "về nhiều hơn số chọn bừa."
)


def _ev(sources: list[Source], steps: list[str], confidence: float | None = None) -> Evidence:
    trace: ReasoningTrace = {"steps": steps}
    if confidence is not None:
        trace["confidenceScore"] = confidence
    return {"sources": sources, "reasoningTrace": trace}


def _sec(match: str, title: str, ev: Evidence) -> Section:
    return {"match": match, "title": title, **ev}


def _sec_heading(heading: str, title: str, ev: Evidence) -> Section:
    return {"heading": heading, "title": title, **ev}


def ml_summary_evidence(mode: str) -> Section:
    return _sec(f"#app-dash-ml-{mode} .app-lab-summary", "Tóm tắt bản dự báo ML", _ev([_ml(mode)], [
        "Ngày đích và số ứng viên được đọc từ đúng danh sách dự báo đang hiển thị.",
        "Mức tin thành phần ML là trọng số đã lưu, dùng để co xác suất thô về nền; không phải xác suất trúng.",
        "Nếu các dòng có mức tin khác nhau, hiển thị khoảng nhỏ nhất–lớn nhất. Thiếu hoặc sai mức tin ở bất kỳ dòng nào thì hiển thị dấu gạch ngang.",
        "Khi mức tin bằng 0, xác suất công bố bằng nền. Thứ hạng phá hòa không chứng minh lợi thế dự báo.",
    ]))


def _theo_thu(f: dict[str, str]) -> Evidence:
    return _ev([_ket_qua(f), _LOTO], [
        "Mỗi kỳ trong sổ kết quả được xếp vào thứ của chính ngày quay, từ Thứ Hai tới Chủ Nhật.",
        "Với từng thứ và từng số 00–99: đếm số kỳ số ấy có mặt ít nhất một lần trong 27 giải; "
        "tỉ lệ = số kỳ có về ÷ số kỳ của thứ ấy.",
        f"Mức nền khi quay công bằng là {LOTO_BASE}% cho mọi số và mọi thứ: 27 giải, trong một giải không có hai số trùng nhau.",
        "Con đầu bảng là con cao nhất trong 100 con nên thường vượt nền ngay cả khi quay công bằng; "
        "mốc so sánh lấy từ các lịch sử giả lập công bằng có cùng số kỳ mỗi thứ.",
        "p của con đầu mỗi thứ hiệu chỉnh Holm cho 7 thứ; q hiệu chỉnh Benjamini–Hochberg trên 700 ô; "
        "ước lượng sau co là Bayes thực nghiệm với một hệ số co chung cho mọi ô.",
    ])


def _thong_ke(f: dict[str, str], *extra: str) -> Evidence:
    return _ev(
        [_ket_qua(f), _LOTO, _DAC_BIET],
        [
            "Đọc sổ kết quả đã lưu (chỉ các kỳ đã quay xong).",
            *extra,
            "Trình duyệt tính lại theo bộ lọc đang chọn trên trang; đổi bộ lọc thì con số đổi theo.",
        ],
    )


_BO_SO = (
    "Bộ số cộng lượt của mọi số trong bộ; mức chọn bừa = số kỳ × số giải được đếm mỗi kỳ × cỡ bộ ÷ 100. Bộ chưa về là "
    "số kỳ kể từ lần gần nhất một số bất kỳ của bộ về; số gan nhất là số có quãng chưa về dài nhất trong bộ."
)
_SOI_PATH_CO = (
    "Xác suất kỳ tới của một đường cầu = tỉ lệ trúng chung của mọi đường cầu + phần riêng của nó, "
    "co theo mức chênh THẬT giữa các cầu (Bayes thực nghiệm trên mọi cặp vị trí × độ trễ, không chỉ "
    "cầu được giữ). Không có phần chênh vượt dao động ngẫu nhiên thì mọi cầu co về tỉ lệ chung"
)
_SOI_PATH = _SOI_PATH_CO + "; cột «Tỷ lệ lịch sử» là tỉ lệ trong mẫu, giữ để đối chiếu."
_SAU_CO = (
    "p là đuôi nhị thức một phía so với nền; q là BH-FDR trên mọi ô của bảng; bảng xếp theo p tăng dần.",
    "Sau co kéo tỉ lệ thô về nền bằng Bayes thực nghiệm với một độ co học chung trên cả bảng; khi chưa ô nào có q < 0,05 thì "
    "ước lượng bằng nền, nên ô may mắn nhất không bị in cao.",
)
_SOI_PATH_CHAY = (
    "Nhánh đang chạy cộng kinh nghiệm theo độ dài chuỗi: tỉ lệ trúng tiếp của mọi đường cầu đang "
    "chạy s kỳ, co về tỉ lệ chung theo mô hình hiệu ứng ngẫu nhiên."
)


def _cau(f: dict[str, str], *extra: str) -> Evidence:
    return _ev(
        [_ket_qua(f), _CAU],
        [
            "Đọc sổ kết quả đã lưu và đánh số 107 vị trí chữ số của mỗi kỳ.",
            "Với mỗi cặp vị trí a < b, ghép số 10·d[a] + d[b] ở từng kỳ.",
            *extra,
            "Cầu chạy N ngày khi N bước liên tiếp gần nhất đều trúng. Đây là thống kê mô tả; "
            "độ dài cầu đã được đo trên toàn lịch sử ở mục «Cầu dài có đáng tin hơn?».",
        ],
    )


def _du_bao_ev(f: dict[str, str], *extra: str) -> Evidence:
    models = [_ml("loto"), _ml("de")]
    return _ev(
        [_du_bao(f), *models, _cham(f)],
        [
            "Mỗi thành phần cho một vector xác suất 100 số, chỉ dùng các kỳ trước kỳ đích.",
            "Trộn theo trọng số mặc định (hoặc vector đã học khi nó thắng mặc định ngoài mẫu), "
            "rồi hiệu chỉnh xác suất.",
            *extra,
            _GHI_CHU_DU_BAO,
        ],
    )


def _so_bong(f: dict[str, str]) -> Section:
    return _sec("#app-main .app-bridge-shadow", "Số bóng", _ev([_CAU], [
        "Số bóng đổi từng chữ số của số kép sang bóng của nó: 0↔5, 1↔6, 2↔7, 3↔8, 4↔9 (44 → 99).",
        "Chỉ hiện kèm để tham khảo cho người quen đọc cặp kép–bóng; số bóng KHÔNG tham gia phép dò cầu và không tính vào phép trúng.",
    ]))


def _cau_keo_ev(f: dict[str, str], *extra: str) -> Evidence:
    return _ev(
        [_CAU_KEO, _ket_qua(f), _CAU],
        [
            "Mỗi tín hiệu của 100 số được chuẩn hoá min–max về 0–1 trong chính kỳ ấy.",
            "LOTO: điểm = 100 × (0,38·xác suất mô hình + 0,18·hỗ trợ đường cầu + 0,14·tỉ lệ về sau "
            "Đặc Biệt hôm nay + 0,13·tỉ lệ về sau LOTO hôm nay + 0,10·tần suất 30 ngày "
            "+ 0,04·cùng thứ + 0,03·xu hướng 7/30 ngày).",
            "Đặc Biệt: điểm = 100 × (0,42·xác suất mô hình + 0,18·tỉ lệ về sau Đặc Biệt hôm nay "
            "+ 0,16·hỗ trợ đường cầu + 0,10·gan + 0,08·cùng thứ + 0,06·tỉ lệ về sau LOTO hôm nay).",
            "Trọng số các tín hiệu đặt cố định, không học; điểm chỉ so được giữa các số trong cùng "
            "một kỳ, không phải xác suất đã hiệu chuẩn.",
            *extra,
        ],
    )


def _trang_chu(f: dict[str, str]) -> tuple[Evidence, list[Section]]:
    page = _ev([_ket_qua(f), _LOTO, _DAC_BIET], ["Đọc sổ kết quả đã lưu.", "Mỗi khối trên trang có cách tính riêng, ghi trong khối ấy."])
    sections = [
        _sec("#live", "Kết quả trực tiếp", _ev([_LIVE, _ket_qua(f)], ["Hiển thị giải đang quay theo đúng thứ tự giải.", "Khi phiên kết thúc, kết quả được lưu vào sổ."])),
        _sec("#ket-qua", "Bảng kết quả", _ev([_ket_qua(f), _LOTO], ["Lấy kỳ quay đã lưu theo ngày đang chọn.", "Bảng LOTO đầu – đuôi tách hai chữ số cuối của 27 giải."])),
        _sec("#ket-qua .app-bridge-best", "Cầu đẹp nhất", _cau(f, "Ô cầu đẹp nhất xếp theo độ dài cầu, rồi theo số cầu cùng báo một số.")),
        _sec("#app-calendar", "Lịch vạn niên", _ev([_LICH], [
            "Ngày dương, ngày âm (kể cả tháng nhuận), can chi, tiết khí và giờ hoàng đạo do bộ tính lịch sinh ra trong trình duyệt — không đọc từ sổ kết quả.",
            "Ngày âm dựa trên điểm sóc; tháng nhuận và tiết khí dựa trên kinh độ Mặt Trời; can chi và giờ hoàng đạo là phép đếm chu kỳ 10 can, 12 chi từ số ngày và tháng, năm âm.",
            "Năm hiển thị giới hạn 1900–2099, tức phạm vi của bộ tính lịch.",
        ])),
        _sec("#app-chat", "Hỏi số liệu", _ev([_ket_qua(f)], [
            "Câu hỏi được đọc thành một trong 12 phép tính thống kê; mọi con số do phép tính ấy sinh ra từ sổ kết quả đã lưu, ngay trong trình duyệt.",
            "Lần về luôn in cạnh kỳ vọng và khoảng 95% của kỳ quay công bằng; kết luận «khác ngẫu nhiên» dùng p sau hiệu chỉnh Holm.",
            "Khung không dự đoán: câu xin số cho kỳ tới được chỉ sang trang Dự đoán kỳ tới.",
        ])),
        _sec("#app-calendar .app-calendar-result, #app-calendar .app-calendar-special", "Đặc Biệt theo ngày", _ev([_ket_qua(f), _DAC_BIET], [
            "Giải Đặc Biệt đã quay của đúng ngày ấy, lấy nguyên từ sổ kết quả đã lưu; chỉ nhận ngày hợp lệ và giải đủ 5 chữ số.",
            "«Hai số cuối» là 2 chữ số cuối của giải; ngày chưa có trong sổ thì không có số.",
        ])),
        _sec("#app-calendar-summary", "Số ngày có kết quả", _ev([_ket_qua(f), _LICH], [
            "Đếm số ngày thuộc tháng đang xem có giải Đặc Biệt trong sổ kết quả.",
        ])),
        _sec("#ma-tran-ngay, #db-tuan-thang", "Bảng theo ngày", _thong_ke(f, "Xếp kết quả đã lưu theo ngày, tuần và tháng.")),
        _sec("#ai-ml", "Điểm cầu-kèo kỳ tới", _cau_keo_ev(f, "Số trên mỗi thanh là điểm của số ấy; thanh dài hơn chỉ nghĩa là xếp trên trong kỳ này.")),
        _sec(".bar-label", "Số được mô tả", _ev([_ket_qua(f)], [
            "Nhãn là số 00–99 (hoặc cặp số) mà thanh bên cạnh mô tả — một định danh, không phải giá trị đo.",
            "Giá trị của số ấy in ở cuối thanh và có cách tính của khối chứa biểu đồ.",
        ])),
        _sec("#mo-phong, #du-doan-vui", "Bảng mô phỏng", _ev([_MO_PHONG, _du_bao(f)], ["Rút hai chữ số cuối theo xác suất mô hình bằng hạt giống cố định của kỳ.", "Phần đầu là số ngẫu nhiên, không mang thông tin.", "Sổ nhật ký chấm bảng đã hiện với kết quả thật."])),
        _sec(".app-simulation-loto", "LOTO từ bảng mô phỏng", _ev([_MO_PHONG], [
            "Lấy hai số cuối của đủ 27 giải trong bảng mô phỏng ngay phía trên, gồm cả Đặc Biệt.",
            "Sắp từ nhỏ đến lớn, giữ số 0 đầu và mỗi lần xuất hiện khi có số trùng.",
            "Đây là các số của bảng mô phỏng, không phải kết quả quay thật hay một danh sách dự báo riêng.",
        ])),
        _sec(".fun-ledger", "Sổ nhật ký mô phỏng", _ev([_MO_PHONG, _ket_qua(f)], [
            "Mỗi kỳ ghi bảng mô phỏng đang hiện lúc 18:10, trước giờ quay; sau giờ ấy dòng của kỳ đóng băng.",
            "Phần chấm tính lại từ sổ kết quả: Đặc Biệt trúng đúng / trúng lộn (2 số cuối đảo), và số vị trí LOTO có về.",
            "Kỳ vọng nếu chỉ do ngẫu nhiên: Đặc Biệt đúng 1/100 mỗi kỳ, lộn 1/100 (trừ số kép), mỗi vị trí LOTO khoảng 23,8%.",
        ])),
        _sec(".fun-ledger td[data-col='sim']", "Số mô phỏng đã ghi", _ev([_MO_PHONG], [
            "Giải Đặc Biệt mô phỏng đã hiện trước giờ quay: 2 số cuối rút theo xác suất mô hình, 3 số đầu là số ngẫu nhiên tất định.",
        ])),
        _sec(".fun-ledger td[data-col='actual']", "Đặc Biệt thật", _ev([_ket_qua(f), _DAC_BIET], [
            "Giải Đặc Biệt đã quay của kỳ ấy, lấy nguyên từ sổ kết quả — không phải số mô phỏng.",
            "So 2 số cuối của nó với 2 số cuối mô phỏng để chấm trúng đúng / trúng lộn.",
        ])),
        _sec(".fun-ledger td[data-col='loto']", "LOTO về", _ev([_MO_PHONG, _ket_qua(f), _LOTO], [
            "Tử số: số vị trí trong 26 giải mô phỏng (trừ Đặc Biệt) mà 2 số cuối có về trong LOTO thật của kỳ ấy.",
            "Mẫu số: 26 vị trí. Nếu chỉ do ngẫu nhiên, mỗi vị trí về với xác suất khoảng 23,8%, tức khoảng 6,2 trên 26.",
        ])),
        _sec("#tan-suat-cap, #tan-suat-loto, #tan-suat-de", "Tần suất", _thong_ke(f, "Đếm số lần mỗi số (hoặc cặp) về trong khung thời gian của bảng.")),
        _sec(".app-ai-score", "Điểm AI của 100 số", _cau_keo_ev(f, "Mỗi ô là điểm của số ấy cho kỳ tới; màu đậm hơn là điểm cao hơn trong cùng ma trận.")),
        _sec("#theo-thu", "LOTO theo thứ", _theo_thu(f)),
        _sec("#gan-nhip", "Gan và nhịp", _thong_ke(f, "Gan = số kỳ kể từ lần về gần nhất; nhịp = khoảng cách giữa hai lần về liên tiếp.")),
        _sec("#cap-lon", "Cặp lộn", _thong_ke(f, "Cặp lộn là hai số đảo chữ số (12 ↔ 21); số kép (11, 22…) xét riêng.")),
        _sec("#dau-duoi-tong", "Đầu · đuôi · tổng", _thong_ke(f, "Đầu = chữ số hàng chục, đuôi = hàng đơn vị, tổng = (đầu + đuôi) mod 10.")),
        _so_bong(f),
        _sec("#duong-cau", "Vị trí đường cầu", _ev([_ket_qua(f), _CAU], [
            "Một đường cầu ghép chữ số ở hai vị trí của kỳ cách kỳ cần báo đúng «độ trễ» ngày thành một số.",
            "«Trúng/Mẫu» đếm trong cửa sổ đã xét số kỳ mà số được báo có về; «Tỷ lệ» là thương của hai số ấy; "
            "«Chuỗi» là số kỳ trúng liền nhau tính tới kỳ mới nhất.",
            "Điểm quy tắc cộng tỉ lệ trúng, chuỗi hiện tại, chuỗi dài nhất, số lần trúng và phần cộng thêm cho cầu có "
            "vị trí ở giải Đặc Biệt, theo hệ số đặt cố định; nó chỉ để xếp hạng, không phải xác suất.",
            _SOI_PATH_CO + ".",
        ])),
        _sec("#number-inspector .inspect-overview", "Căn cứ của số đang chọn", _cau_keo_ev(
            f,
            "Xác suất = độ tin × xác suất thô của mô hình + (1 − độ tin) × mức nền; với Đặc Biệt, cả 100 số được chia "
            "lại cho tổng bằng 100%.",
            "Độ tin = 20 × phần log-loss và Brier mà xác suất thô giảm được so với mức nền trên khối thẩm định, chặn "
            "trong 0–1; không có kỹ năng thì mọi số in đúng mức nền.",
            "Số kỳ đã về, gan và số lần về sau Đặc Biệt của kỳ mới nhất là số đếm thẳng từ sổ kết quả, in cạnh mức của "
            "kỳ quay công bằng.",
        )),
        _sec("#backtest", "Kiểm định AI/ML", _ev([_CAU_KEO, _ket_qua(f)], [
            "Mô hình cầu-kèo học rồi hiệu chỉnh trên các ngày cũ; khối ngày cuối chỉ để chấm. Mỗi ngày xếp 100 số theo xác suất của mô hình và lấy K số đầu.",
            "Tỷ lệ = số ngày có ít nhất một trong K số về ÷ số ngày chấm. «Chọn bừa» là xác suất ấy của K số bất kỳ khi kỳ quay công bằng: với LOTO tính trên 27 giải, trong một giải không có hai số trùng nhau; với Đặc Biệt là K/100.",
            "p là đuôi nhị thức một phía của số ngày trúng so với chọn bừa, hiệu chỉnh Holm trên mọi nhóm K của hai bảng.",
            f"Số trúng mỗi ngày đếm số con khác nhau trong K số có về; K số bất kỳ trúng trung bình K × {LOTO_BASE}% với LOTO, K × 1% với Đặc Biệt.",
        ])),
        _sec(".app-next-day", "Hôm trước → hôm sau", _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
            "Chỉ dùng cặp ngày lịch liên tiếp: số của hôm trước (hai số cuối Đặc Biệt, hoặc một số LOTO) và số LOTO của hôm sau.",
            "Tỉ lệ thô = số lần số hôm sau có về ÷ số kỳ có số hôm trước; mức nền là tỉ lệ có về của chính số hôm sau ấy, sau mọi số hôm trước.",
            *_SAU_CO,
        ])),
        _sec(".app-first-prize-gap", "Giải nhất lâu chưa về", _ev([_ket_qua(f)], [
            "Lấy hai số cuối của giải nhất ở từng kỳ đã lưu.",
            "Gan = số kỳ kể từ lần về gần nhất; nhịp = khoảng cách giữa hai lần về liên tiếp.",
        ])),
        _sec(".app-month-loto", "Tần suất LOTO của tháng", _ev([_ket_qua(f), _LOTO], [
            "Chỉ đếm các kỳ của tháng đang chạy: số lượt về tính cả nháy, số ngày có về ít nhất một lần, tỉ lệ ngày có về và số lượt "
            "trung bình mỗi kỳ.",
            "Điểm Z = (số lượt về − 1% số vị trí) ÷ độ lệch chuẩn khi mỗi vị trí rút đều; đứng đầu trong 100 số nên thường cao "
            "ngay cả khi quay công bằng.",
        ])),
    ]
    return page, sections


def _vung(region: str) -> tuple[Evidence, list[Section]]:
    return _ev([{
        "title": f"Sổ kết quả {region} đã lưu",
        "snippet": "Kết quả theo tỉnh/thành mỗi ngày quay, từ giải tám tới Đặc Biệt; lưu riêng, "
                   "không dùng trong dự báo XSMB.",
    }], [
        "Đọc sổ kết quả vùng đã lưu, nhóm theo ngày quay rồi theo tỉnh/thành.",
        "Hiển thị nguyên số đã công bố; bộ lọc ngày và tỉnh chỉ ẩn/hiện, không tính lại.",
    ]), [_sec(".rg-evidence", f"Kiểm định ngẫu nhiên và mốc xác suất {region}", _ev([{
        "title": f"Kiểm định từng đài {region}",
        "snippet": "Tám phép kiểm cho từng đài, phân phối chuẩn lấy bằng mô phỏng đúng cấu trúc 18 giải; "
                   "hiệu chỉnh đa kiểm trên mọi (đài × phép kiểm) của miền.",
    }, {
        "title": f"Phép chấm tiến cứu {region}",
        "snippet": "Mỗi cách dự báo chỉ đọc các kỳ trước ngày đích rồi được chấm bằng log-loss trên kỳ ấy, "
                   "so với dự báo đều.",
    }], [
        "Mức nền một con lô ở một đài là 1 − 0,99¹⁸ (18 giải mỗi kỳ); đuôi Đặc Biệt là 1/100.",
        "Mỗi đài được kiểm riêng vì là một bộ lồng cầu riêng; p của phép theo lồng lấy từ đuôi χ², các phép "
        "còn lại lấy từ mô phỏng.",
        "Lợi log-loss dương nghĩa là tốt hơn dự báo đều; khoảng 95% lấy mẫu lại theo ngày quay, p hiệu chỉnh Holm.",
        "Độ lệch thấy trên dữ liệu cũ chỉ được coi là xác nhận khi phép kiểm đã đăng ký vượt ngưỡng trên các kỳ "
        "quay SAU ngày đăng ký.",
    ]))]


def _vietlott(step: str, *, overview: bool = False, picks: bool = False) -> tuple[Evidence, list[Section]]:
    evidence = _ev([{
        "title": "Sổ kết quả Vietlott đã xác thực",
        "snippet": "Kết quả bảy sản phẩm đang phát hành, đối chiếu giữa các nguồn theo đúng mã kỳ và "
                   "ngày; bảng giải đúng mã kỳ, giá trị chưa công bố để trống. Không dùng trong dự báo XSMB.",
    }, {
        "title": "Bộ dự báo tự học Vietlott",
        "snippet": "Dự báo ghi TRƯỚC kỳ quay vào sổ rồi chấm với kết quả thật; e-value hợp lệ ở mọi "
                   "thời điểm đo xem mô hình có vượt máy quay công bằng không.",
    }], [
        "Đọc sổ kết quả và sổ dự báo của engine Vietlott.",
        step,
    ])
    sections = []
    if picks:
        sections.append({'match': '#vl-picks', 'title': 'Bộ số nháp của bạn', **_ev([{
            'title': 'Bộ số nháp trên thiết bị',
            'snippet': 'Số do bạn chọn trong trình duyệt; không đọc sổ kết quả và không gửi đặt vé.',
        }], [
            'Chọn tối đa sáu số khác nhau trong miền của sản phẩm.',
            'Chọn nhanh xáo trộn ngẫu nhiên toàn miền rồi lấy sáu số; không dùng mô hình dự báo.',
            'Xem trước và tải bộ số nháp trên thiết bị; chưa phải vé đã mua.',
        ])})
    if not overview:
        return evidence, sections
    for heading, title, rule in [
        ('Tần suất số chính', 'Tần suất số chính Vietlott', 'Đếm mỗi số chính tối đa một lần trong một kỳ; chia số kỳ có số đó cho tổng kỳ khảo sát. Không tính số đặc biệt.'),
        ('Cặp số cùng xuất hiện', 'Cặp số Vietlott cùng kỳ', 'Lấy mọi cặp không thứ tự của các số chính trong từng kỳ; cộng số kỳ cùng xuất hiện rồi xếp 10 cặp đầu mỗi sản phẩm.'),
        ('Hot / Cold', 'Số xuất hiện nhiều và ít', 'Xếp các số theo số kỳ xuất hiện trong cửa sổ công bố; gồm cả số có tần suất 0. Hòa thì theo giá trị số, không suy ra xác suất kỳ sau.'),
    ]:
        sections.append({'heading': heading, 'title': title,
                         **_ev([{'title': 'Các kỳ gần nhất được công bố của từng sản phẩm',
                                  'snippet': 'Số kỳ khảo sát được ghi cạnh từng sản phẩm; không trộn sản phẩm hoặc mở rộng thành toàn lịch sử.'}], [rule])})
    return evidence, sections


def _lo_vip(f: dict[str, str]) -> tuple[Evidence, list[Section]]:
    loc: Source = {
        "title": "Mô hình Lô VIP, cặp xiên 2 và lượt thử thứ hai",
        "snippet": (
            "Mô hình Lô VIP dự báo con về ≥ 2 nháy ở kỳ sau từ kinh nghiệm cầu kèo, cầu hai nháy, cầu "
            "LOTO và dữ liệu nhiều nháy; luật cặp xiên 2 xếp 4 950 cặp theo số kỳ cùng về gần đây; lượt "
            "thử thứ hai dò thêm các chiến lược thường gặp. Cả ba chấm ngoài mẫu, so với chọn bừa trên "
            "chính các kỳ đã quay."
        ),
        "url": "lo-vip-nhieu-nhay.html",
    }
    null = "Chọn bừa k con trong cùng kỳ trúng theo phân phối siêu bội; cộng qua các kỳ ra z và p một phía."
    return _ev([loc, _ket_qua(f), _LOTO], [
        "Một con trúng «nhiều nháy» khi về từ hai lần trở lên trong 27 lô của kỳ.",
        "Mỗi khối trên trang có cách tính riêng, ghi trong khối ấy.",
    ]), [
        _sec_heading("Kết luận từ phép đo", "Kết luận từ phép đo", _ev([loc, _ket_qua(f)], [
            "Walk-forward: mỗi kỳ được dự báo bằng mô hình học trên các kỳ trước nó, học lại theo khối.",
            "Tỉ lệ trúng = số lượt top-k về ≥ 2 nháy / số lượt chọn. Khoảng tin cậy Wilson 95% trên cỡ "
            "mẫu hiệu dụng theo cụm kỳ: số lượt chọn chia cho deff = phương sai số trúng từng kỳ / "
            "(k·p·(1 − p)).",
            null,
            "Walk-forward trên lịch sử đến ngày chốt mô hình là mô tả hồi cứu (mô hình được thiết kế sau "
            "khi đã xem lịch sử ấy). Mức tin chỉ tính trên các kỳ quay sau ngày chốt.",
            "Trang chấm lại mỗi ngày, nên mức tin dùng p luôn hợp lệ: e-process = trung bình trên lưới λ "
            "của tích (1 + λ·(trúng − kỳ vọng chọn bừa)) qua các kỳ tiến cứu; p = 1 / giá trị lớn nhất "
            "của nó (bất đẳng thức Ville).",
            "Mức tin suy từ lift và p luôn hợp lệ theo ngưỡng in trên trang; kết luận «hơn / không "
            "hơn» suy từ mức tin ấy và từ kết quả lượt thử thứ hai.",
        ])),
        _sec_heading("Lô VIP ≥ 2 nháy", "Năm con dự báo cho kỳ kế tiếp", _ev([loc, _ket_qua(f)], [
            "Đặc trưng của mỗi con chỉ đọc các kỳ đã quay: kinh nghiệm cầu kèo (tần suất, gan, lô rơi, "
            "quan hệ với Đặc Biệt, đường chữ số, tỉ lệ từng về sau các lô vừa ra), số cầu hai nháy và cầu LOTO "
            "đang chạy báo con ấy, và dữ liệu nhiều nháy.",
            "Hồi quy logistic, nhãn là kỳ sau về ≥ 2 nháy, độ điều chuẩn chọn bằng thẩm định trong theo "
            "thời gian; xác suất thô hiệu chỉnh trên các lượt chọn ngoài mẫu. Lý do = tín hiệu có đóng "
            "góp dương lớn nhất.",
            "Xác suất in ra = độ tin × xác suất thô + (1 − độ tin) × mức nền. Độ tin = 20 × phần log-loss và "
            "Brier xác suất thô giảm được so với mức nền trên các kỳ đã chấm gần nhất, chặn trong 0–1; không có "
            "kỹ năng thì mọi con in đúng mức nền.",
            "Kinh nghiệm cầu hai nháy = số lần một con có chừng ấy cầu hai nháy đang chạy báo rồi về ≥ 2 "
            "nháy ở kỳ sau / số lần như thế, đếm trên mọi kỳ.",
            "Dòng số đo: tỉ lệ trúng của top-5 trên mọi kỳ đã chấm so với chọn bừa 5 con trong cùng "
            "kỳ, và phần tiến cứu sau ngày chốt mô hình.",
        ])),
        _sec_heading("Xiên 2", "Năm cặp xiên 2 cho kỳ kế tiếp", _ev([loc, _ket_qua(f)], [
            "Điểm của một cặp = số kỳ trong 100 kỳ gần nhất mà cả hai con cùng về; hoà điểm thì cặp "
            "cùng về gần đây hơn đứng trước. Mỗi con nằm trong tối đa hai cặp.",
            f"Quay công bằng thì hai con định trước cùng về với xác suất {PAIR_BASE}%. Mốc so là chọn bừa "
            "cùng số cặp trong cùng kỳ: kỳ có d con khác nhau về thì C(d, 2) trong 4 950 cặp cùng về.",
            "Kết luận chỉ suy từ p luôn hợp lệ trên các kỳ sau ngày chốt luật; chưa đạt thì trang ghi "
            "«chưa có bằng chứng», không ghi «không hơn».",
        ])),
        _sec_heading("10 kỳ gần nhất", "Các kỳ gần nhất của kiểm chứng", _ev([loc, _ket_qua(f)], [
            "Mỗi hàng là một kỳ của chính kiểm chứng walk-forward: các con và các cặp đã chọn trước "
            "kỳ quay, số nháy thật của từng con, và cặp nào đã cùng về.",
        ])),
        _sec_heading("Lượt thử thứ hai", "Lượt thử thứ hai", _ev([loc, _ket_qua(f)], [
            "Giai đoạn phát triển: mọi chiến lược được chấm, p hiệu chỉnh Holm; chiến lược có z cao "
            "nhất là ứng viên duy nhất.",
            "Giai đoạn kiểm (các kỳ cuối) chỉ quyết định ứng viên ấy theo ngưỡng α in trên trang.",
            null,
        ])),
        _sec_heading("Ít nhất một con về", "Ít nhất một con về", _ev([loc], [
            "Tỉ lệ kỳ của giai đoạn kiểm có ít nhất một con trong top-k về ≥ 2 nháy (hoặc ≥ 1 nháy).",
            "Hai tỉ lệ đo trên cùng các kỳ nên là cặp: sai số chuẩn của hiệu = độ lệch chuẩn của hiệu "
            "từng kỳ (ứng viên có con về − chọn bừa có con về) chia căn của số kỳ.",
        ])),
        _sec_heading("Phép đo có đủ nhạy", "Phép kiểm độ nhạy", _ev([loc], [
            "Lịch sử giả định cùng độ dài, 27 lô đều trên 00–99, có cài thêm ≥ 2 nháy cho vài con.",
            "Chạy đúng giao thức lượt thử thứ hai trên lịch sử ấy: giao thức phải tìm ra và qua được "
            "giai đoạn kiểm thì kết luận âm trên dữ liệu thật mới có nghĩa.",
        ])),
    ]


def _catalog(f: dict[str, str]) -> dict[str, tuple[Evidence, list[Section]]]:
    tk = lambda *extra: (_thong_ke(f, *extra), [])
    cau = lambda *extra: (_cau(f, *extra), [])
    home = _trang_chu(f)
    return {
        "index.html": home,
        "404.html": (_ev([_DIA_CHI_DA_GOP], ["Trang báo không có địa chỉ; địa chỉ của trang đã gộp được chuyển sang trang mới."]), []),
        "live.html": (_ev([_LIVE, _ket_qua(f)], ["Hiển thị giải đang quay theo đúng thứ tự giải.", "Dự đoán trong ngày là 10 số đứng đầu bảng Cầu Kèo, chụp cho đúng ngày quay trước giờ quay; " + _GHI_CHU_CAU_KEO]), [
            _sec("#live-predictions", "Dự đoán trong ngày · Cầu Kèo", _cau_keo_ev(
                {k: v for k, v in f.items() if k != "target"},
                "Số hiển thị là 10 số có điểm cầu-kèo cao nhất trong bảng đã chụp cho đúng ngày quay "
                "ghi ở đầu khối — cùng bộ số khối «kỳ tới» của trang chủ hiện trước kỳ quay ấy, "
                "không phải kết quả.",
                _GHI_CHU_CAU_KEO,
            )),
            _sec("#live-weekday", "LOTO theo thứ", _theo_thu(f)),
            _sec("#live-scorecard", "Đối chiếu phỏng đoán với kết quả", _ev(
                [_LIVE, {
                    "title": "Sổ phỏng đoán đóng băng của kỳ",
                    "snippet": (
                        "Mọi danh sách số các trang công bố cho kỳ này — tổ hợp xác suất, Cầu Kèo, ML, "
                        "hệ ba tác tử, Lô VIP, xiên 2, cầu đẹp nhất, các trang soi cầu, dàn theo phương pháp và bảng mô phỏng — "
                        "chụp và khoá lúc 18:10 giờ Việt Nam, trước khi kỳ quay bắt đầu."
                    ),
                }],
                [
                    "Mỗi mục mang luật trúng của chính trang đã liệt kê nó: LOTO về ít nhất một nháy, "
                    "Lô VIP về từ hai nháy, cầu lộn cộng gộp nháy hai chiều, xiên 2 cần cả hai số, "
                    "Đặc Biệt so hai số cuối, cầu Đặc Biệt chạm so hàng chục hoặc hàng đơn vị, dàn cần hai số cuối Đặc "
                    "Biệt nằm trong dàn.",
                    "Hàng trước giờ quay in xác suất đã công bố; mục chỉ xếp hạng in xác suất chọn bừa "
                    "chính xác của đúng sự kiện ấy (27 giải đều trên 00–99, trong một giải không có hai số trùng nhau).",
                    "Hàng sau giờ quay chấm dần theo giải đã về; một mục chỉ trượt khi phần kết quả "
                    "liên quan đã đủ.",
                    "Mọi số trước giờ quay mở được vị trí đường cầu, tính lại từ kết quả đã lưu và chỉ gắn khi "
                    "số cầu tính lại trùng số trang đã in. Danh sách cầu (cầu đẹp nhất, bảy trang soi cầu, soi "
                    "đường) mở chính các cầu của nó; danh sách khác (tổ hợp, Cầu Kèo, ML…) không chọn số theo "
                    "cầu, nên bảng tra các cầu đang chạy trên trang Cầu LOTO (từ 3 kỳ) hoặc Cầu Đặc Biệt (chạm, "
                    "từ 2 kỳ) ghép ra đúng số ấy. Dàn theo phương pháp mở đủ các số của dàn.",
                    "Khi kỳ trước đã quay xong, mỗi danh sách có ba hàng để tra trong một chỗ: trước giờ quay của "
                    "kỳ sắp quay, rồi trước và sau giờ quay của kỳ vừa quay (trùng bảng kết quả đầu trang), nên "
                    "dấu về/trượt giữ tới phiên kế tiếp. Mỗi hàng ghi rõ kỳ của nó.",
                    "Danh sách của kỳ sắp quay chỉ hiện khi đã được tính sau kết quả kỳ vừa quay; trước đó hàng ấy "
                    "là khung chờ, không dùng lại số của kỳ trước. Hàng trước giờ quay ghi giờ ghi sổ, và hàng kỳ "
                    "sắp quay ghi số mục trùng với danh sách kỳ vừa quay: mô hình đổi rất ít giữa hai kỳ liền nhau "
                    "nên hai danh sách có thể trùng nhiều dù đã tính lại.",
                    "Khối «Thành tích qua các kỳ đã quay» cộng mọi kỳ đã có đủ 27 giải: mỗi danh sách trúng bao "
                    "nhiêu mục so với chọn bừa, chấm theo kỳ trên 20.000 kỳ quay công bằng mô phỏng, p hai phía "
                    "hiệu chỉnh Holm trên mọi danh sách.",
                    "Biểu đồ trong khối ấy vẽ số mục trúng trừ số mục chọn bừa kỳ vọng, cộng dồn qua các kỳ, cùng "
                    "dải chứa trọn 95% đường của các chuỗi kỳ quay công bằng mô phỏng trên mọi kỳ cùng lúc: một "
                    "danh sách ra ngoài dải là dấu hiệu ở mức 5% cho riêng nó, còn với nhiều danh sách thì vài danh "
                    "sách ra ngoài dải vẫn là bình thường; một đợt trúng ít trong dải không phải là mô hình kém đi.",
                    "Tỉ lệ trúng của một kỳ là một mẫu rất nhỏ; so sánh có ý nghĩa cần nhiều kỳ, như trang "
                    "Chất lượng mô hình đã làm.",
                ],
            )),
        ]),
        "so-ket-qua-truyen-thong.html": (_ev([_ket_qua(f), _LOTO], ["Lấy đúng kỳ quay đã lưu theo bộ lọc ngày.", "Bảng LOTO đầu – đuôi tách hai chữ số cuối của 27 giải."]), []),
        "ket-qua-mien-trung.html": _vung("Miền Trung"),
        "ket-qua-mien-nam.html": _vung("Miền Nam"),
        "vietlott.html": _vietlott("Bảng tổng quan lấy kỳ mới nhất đã lưu của từng sản phẩm.", overview=True),
        "vietlott-lotto-535.html": _vietlott("Mỗi kỳ 5 số và số đặc biệt, kỳ mới nhất trước."),
        "vietlott-mega-645.html": _vietlott("Mỗi kỳ 6 số, kèm giá trị jackpot đã công bố.", picks=True),
        "vietlott-power-655.html": _vietlott("Mỗi kỳ 6 số và số đặc biệt, kèm hai giá trị jackpot.", picks=True),
        "vietlott-max-3d.html": _vietlott("Mỗi kỳ 20 bộ ba số theo bốn hạng giải."),
        "vietlott-max-3d-pro.html": _vietlott("Mỗi kỳ 20 bộ ba số theo bốn hạng giải."),
        "vietlott-keno.html": _vietlott("Mỗi kỳ 20 số."),
        "vietlott-bingo18.html": _vietlott("Mỗi kỳ 3 số, kèm tổng và nhóm tổng."),
        "bang-dac-biet.html": tk(
            "Giải Đặc Biệt đủ 5 chữ số, ba cách xem: theo tuần (hàng là tuần, cột là thứ), theo tháng "
            "(trọn một năm: hàng là ngày, cột là tháng) và theo năm (một tháng qua mọi năm: hàng là năm, "
            "cột là ngày)."
        ),
        "chu-ky-dac-biet.html": tk(
            "Từng con 00–99 ở giải Đặc Biệt: lần về gần nhất, số kỳ chưa về, chu kỳ dài nhất và số lần về trong dải."
        ),
        "giai-db-ngay-mai.html": tk("Chọn cùng hai số cuối giải Đặc Biệt, liệt kê các lần xuất hiện từ mới đến cũ và đối chiếu kết quả của đúng ngày lịch kế tiếp. LOTO cạnh mỗi giải Đặc Biệt lấy hai số cuối của 27 giải trong chính ngày đó, giữ đủ số nháy khi trùng. Ngày thiếu hoặc đang chờ không được thay bằng ngày khác và không được tính vào tần suất kết quả hôm sau."),
        "lo-vip-nhieu-nhay.html": _lo_vip(f),
        "tan-suat-loto.html": tk("Ma trận con lô × từng kỳ: mỗi ô là số nháy của con lô ở kỳ ấy."),
        "tan-suat-cap-loto.html": tk("Ma trận 50 họ cặp × từng kỳ; kèm bảng đồng xuất hiện."),
        "cap-lon-loto.html": tk("45 cặp lộn thật (đảo hai chữ số), kèm 10 số kép liệt kê riêng.", _BO_SO),
        "cau-giai-dac-biet.html": tk("Tần suất hai số cuối giải Đặc Biệt theo Đầu, cặp lộn kèm số lần, ba kỳ gần nhất.", _BO_SO),
        "giai-dac-biet-theo-tong.html": tk("Tổng = (Đầu + Đuôi) mod 10. Gan theo tổng, chuyển tổng và chẵn lẻ hôm sau."),
        "dau-duoi-loto.html": tk("Phân bố chữ số đầu và chữ số đuôi của toàn bộ LOTO trong dải đã chọn."),
        "lo-gan.html": tk("Số kỳ chưa về của từng con LOTO, gan cực đại trong lịch sử, và cặp lô gan."),
        "thong-ke.html": (_ev([_ket_qua(f), _LOTO, _DAC_BIET], [
            "Đọc sổ kết quả đã lưu và các bảng số đo thống kê ghi sau mỗi kỳ quay.",
            "Mỗi khối đặt số đo hiện tại cạnh mức kỳ vọng khi quay công bằng; p và q in đúng giá trị của bảng "
            "kiểm định, q là p sau hiệu chỉnh nhiều phép thử trên 100 số.",
            "Trang chỉ đổi khi có kỳ mới; bảng đầy đủ có bộ lọc nằm ở trang liên kết của từng khối.",
        ]), []),
        "soi-cau-vi-tri.html": (_cau(f, "Lộn thì cộng gộp nháy của cả hai chiều; số kép chỉ là một số (số bóng chỉ hiện kèm)."), [_so_bong(f)]),
        "soi-cau-loto.html": cau("Bước trúng: n hoặc số lộn của n về ở kỳ kế tiếp (≥ 1 nháy, cộng cả hai chiều)."),
        "soi-cau-hai-nhay.html": cau("Bước trúng: n về ≥ 2 nháy, hoặc n và số lộn (khác n) cùng về ở kỳ kế tiếp."),
        "soi-cau-bach-thu.html": cau("Bước trúng: đúng n về ở kỳ kế tiếp (không tính số lộn)."),
        "soi-cau-dac-biet.html": cau("Bước trúng: một chữ số của n trùng hàng chục hoặc hàng đơn vị hai số cuối Đặc Biệt kỳ kế tiếp."),
        "soi-cau-dac-biet-bo-so.html": cau("Bước trúng: n của kỳ sau cùng bộ với n của kỳ trước; cầu báo Đặc Biệt kỳ sau rơi vào bộ ấy."),
        "soi-cau-dac-biet-theo-thu.html": cau("Như cầu Đặc Biệt, nhưng chỉ trên các kỳ cùng một thứ trong tuần."),
        "soi-cau-loto-theo-thu.html": cau("Như cầu LOTO, nhưng chỉ trên các kỳ cùng một thứ trong tuần."),
        "soi-path-loto-active.html": cau("Ngày neo, số ngày cầu chạy và trạng thái ghi ở đầu trang.", _SOI_PATH, _SOI_PATH_CHAY),
        "soi-path-loto-stable.html": cau("Ngày neo, số ngày cầu chạy và trạng thái ghi ở đầu trang.", _SOI_PATH),
        "soi-path-de-active.html": cau("Ngày neo, số ngày cầu chạy và trạng thái ghi ở đầu trang.", _SOI_PATH, _SOI_PATH_CHAY),
        "soi-path-de-stable.html": cau("Ngày neo, số ngày cầu chạy và trạng thái ghi ở đầu trang.", _SOI_PATH),
        "du-doan-ky-toi.html": (_ev([_SO_PHONG_DOAN, _THANH_TICH, _du_bao(f), _cham(f)], [
            "Gom mọi danh sách của sổ phỏng đoán kỳ tới về một trang: Đặc Biệt trước, LOTO sau; trong mỗi "
            "phần, mô hình xác suất trước, soi cầu và dàn số sau.",
            "Khối «Có quy luật nào không?» đứng đầu phần Đặc Biệt: máy dò xét lại hàng chục triệu cách lấy số trên cả "
            "sổ sau mỗi kỳ và in bằng chứng của chúng; đó là mô hình chạy bóng, không vào tổ hợp.",
            "Mỗi mục in luật trúng và xác suất chọn bừa của chính nó; mô hình xác suất in thêm xác suất đã "
            "công bố.",
            "Dưới mỗi danh sách là số mục trúng trừ số mục chọn bừa kỳ vọng, cộng dồn qua các kỳ đã quay, cùng "
            "dải chứa 95% đường của kỳ quay công bằng trên mọi kỳ cùng lúc.",
            "Bản đồ đồng thuận đếm số danh sách nêu đích danh từng số; các danh sách dùng chung dữ liệu nên "
            "không độc lập, và kết luận đầu trang in từ p của sổ thành tích.",
        ]), []),
        "dashboard.html": (_du_bao_ev(f, "Số trong bảng xác suất và danh sách gợi ý là xác suất (hoặc thứ hạng) của số ấy cho kỳ kế tiếp.", "Nhóm «Thành phần học máy» in các số đứng đầu của riêng thành phần ML; mỗi hàng mở được phép co về nền của chính số ấy."), [
            ml_summary_evidence("loto"),
            ml_summary_evidence("de"),
            _sec(".ai-status-strip", "Phạm vi và xuất xứ mô hình", _ev([_ket_qua(f), _trong_so(f)], [
                "Ngày dữ liệu là ngày kỳ quay mới nhất đã lưu. Đây không phải ngày đích của mọi tệp dự báo.",
                "Hai trạng thái trọng số đọc đúng xuất xứ của từng kênh: mặc định, đã học, hoặc cổng từ chối đề bạt.",
            ])),
            _sec_heading("Trọng số", "Trọng số tổ hợp và cổng thẩm định", _ev([_trong_so(f), _cham(f)], [
                "Mỗi thành phần đóng góp theo một trọng số; mặc định là vector cố định.",
                "Vector học từ các ngày gần đây chỉ được dùng khi thắng vector MẶC ĐỊNH trên lát kiểm ngoài mẫu (ngày chưa dùng để học) với biên ≥ 0,20%.",
                "Các số trong khối là trọng số, hoặc chỉ số của cổng: logloss/Brier từng vector, số ngày học/kiểm, biên thắng và khoảng tin cậy.",
            ])),
            _sec_heading("Danh sách gợi ý", "Tệp danh sách gợi ý", _ev([_du_bao(f), _trong_so(f)], [
                "Khối in tệp danh sách gợi ý đã ghi cho kỳ tới: các số được chọn từ vector xác suất đã công bố, kèm siêu dữ liệu của lần chạy.",
                "Siêu dữ liệu là bản sao giá trị đã ghi trong tệp — trọng số áp dụng thực tế, số ngày lịch sử, cỡ mẫu và chênh logloss/Brier của cổng — không phải xác suất của một số.",
                "Cách học trọng số và luật của cổng nằm ở khối «Trọng số».",
            ])),
            _sec_heading("Hiệu chỉnh", "Hiệu chỉnh xác suất", _ev([_trong_so(f), _cham(f)], [
                f"Trước hiệu chỉnh, vector trộn được chốt mức. LOTO: nhân mọi số với cùng một hệ số để tổng xác suất bằng số con khác nhau kỳ vọng mỗi kỳ, {LOTO_BASE} — thứ hạng giữ nguyên. Đặc Biệt: chuẩn hoá về tổng 1 và dành 5% cho phân phối đều.",
                "Sau khi trộn, xác suất được hiệu chỉnh bằng tham số học trên một khối ngày RIÊNG, nằm sau khối dùng để học trọng số (hai khối không chồng nhau).",
                "Các số trong khối là tham số hiệu chỉnh hoặc logloss/Brier trên khối hiệu chỉnh.",
            ])),
        ]),
        "model-quality.html": (_ev([_cham(f), _du_bao(f)], [
            "Chấm vector xác suất đã công bố của từng kỳ với kết quả thật.",
            "Mỗi khối trên trang có cách tính riêng, ghi trong khối ấy.",
        ]), [
            _sec_heading("Đã sửa một lỗi đơn vị", "Sửa đơn vị Brier", _ev([_cham(f)], [
                "Đếm số dòng Brier Đặc Biệt trong lịch sử đã lưu từng ghi theo trung bình 100 lớp và đã được đổi sang tổng 100 lớp như các dòng mới.",
                "Dòng cũ được nhận ra bằng bất biến toán học của đơn vị, không bằng mốc ngày cứng.",
            ])),
            _sec_heading("Nguồn của các con số", "Nguồn chấm", _ev([_cham(f), _du_bao(f)], [
                "Số lớn là số kỳ đã chấm: vector đã công bố trước kỳ quay so với kết quả thật (hoặc bản dựng lại khi chưa đủ kỳ đã công bố).",
                "Kỹ năng một kỳ = 1 − logloss mô hình / logloss dự báo hằng số; dòng bộ theo dõi là trung bình các kỳ gần nhất kèm khoảng ± z × sai số chuẩn.",
                "Bộ theo dõi báo động khi khoảng ấy rời 0 theo hướng nào cũng vậy.",
            ])),
            _sec_heading("Vì sao kỹ năng gần bằng 0", "Phân rã Brier", _ev([_cham(f)], [
                "Chia mọi ô (kỳ × số) thành 10 nhóm theo phân vị của xác suất dự báo — đúng các nhóm của biểu đồ hiệu chỉnh.",
                "Độ tin cậy = trung bình có trọng số (dự báo − thực tế)² theo nhóm; độ phân giải = trung bình có trọng số (thực tế nhóm − tỉ lệ chung)²; độ bất định = tỉ lệ chung × (1 − tỉ lệ chung).",
                "Tin cậy − phân giải + bất định bằng đúng Brier của dự báo đã gộp nhóm; Brier đo trực tiếp lệch một phần dư do chia nhóm.",
            ])),
            _sec_heading("Độ hiệu chỉnh", "Độ hiệu chỉnh", _ev([_cham(f)], [
                "Chia mọi ô (kỳ × số) thành 10 nhóm theo phân vị của xác suất dự báo.",
                "Mỗi nhóm: số ô, xác suất dự báo trung bình, tỉ lệ về thực tế, và khoảng Wilson 95% của tỉ lệ ấy.",
            ])),
            _sec_heading("Độ sắc", "Độ sắc", _ev([_cham(f)], [
                "Chia khoảng [nhỏ nhất, lớn nhất] của mọi xác suất dự báo thành 24 khoảng đều; mỗi cột là số ô (kỳ × số) rơi vào khoảng ấy.",
                "Độ lệch chuẩn của xác suất dự báo, và tỉ số của nó với tỉ lệ nền, đo mô hình dám rời nền bao xa.",
            ])),
            _sec_heading("Kỹ năng theo thời gian", "Kỹ năng theo thời gian", _ev([_cham(f)], [
                "Kỹ năng từng kỳ = 1 − logloss mô hình / logloss dự báo hằng số; 0 là ngang hằng số.",
                "Đường tích luỹ là trung bình các kỳ tới ngày ấy; dải là ±1,96 × sai số chuẩn của trung bình.",
                "Tỉ lệ «tệ hơn đường cơ sở» đếm số kỳ có kỹ năng âm.",
            ])),
            _sec_heading("Hiệu chỉnh gộp và thứ hạng", "Hiệu chỉnh gộp và thứ hạng", _ev([_cham(f)], [
                "ECE = trung bình có trọng số |dự báo − thực tế| trên đúng 10 nhóm của biểu đồ hiệu chỉnh.",
                "Mốc so của ECE: rút lại kết cục 500 lần đúng theo chính các xác suất ấy (LOTO: 27 giải mỗi kỳ), rồi tính ECE; p là tỉ lệ lần rút có ECE không nhỏ hơn ECE thật.",
                "LOTO: AUC từng kỳ = xác suất một con đã về được xếp trên một con không về, hoà tính nửa; Đặc Biệt: hạng nghịch đảo của con đã về, hoà chia đều.",
                "Khoảng 95% lấy mẫu lại theo kỳ quay; p của thứ hạng là phép xáo nhãn trong từng kỳ, giữ nguyên số con về của kỳ ấy.",
            ])),
            _sec_heading("Kỹ năng theo tháng", "Kỹ năng theo tháng", _ev([_cham(f)], [
                "Gom kỹ năng từng kỳ của chuỗi đã công bố theo tháng lịch; mỗi tháng: số kỳ, trung bình và khoảng ±1,96 × sai số chuẩn.",
                "«Khác 0» khi khoảng của tháng ấy không chứa 0; với khoảng 95%, cứ hai mươi tháng sẽ có một tháng lệch chỉ do may rủi.",
            ])),
            _sec_heading("Sổ đăng ký mô hình", "Sổ đăng ký mô hình", _ev([_cham(f), _du_bao(f)], [
                "Mỗi dòng là một mắt xích của chuỗi dự báo; trạng thái đọc từ cổng của chính mắt xích ấy (độ tin, cổng chất lượng, cổng đề bạt), không suy từ giá trị xác suất.",
                "«Học tới» là ngày dữ liệu cuối cùng mắt xích ấy được học hoặc được chấm.",
                "Sổ lịch sử ghi thêm một dòng mỗi lần một mắt xích đổi định nghĩa hoặc đổi trạng thái cổng.",
            ])),
        ]),
        "do-tin-cay.html": (_ev([_NULL, _ket_qua(f), _cham(f)], [
            "Đọc sổ kết quả đã lưu và phân phối null của 10 000 lịch sử ngẫu nhiên cùng độ dài.",
            "Mỗi khối trên trang có cách tính riêng, ghi trong khối ấy.",
        ]), [
            _sec_heading("Hệ tự học", "Hệ tự học ba tác tử XSMB", _ev([_ket_qua(f), _cham(f)], [
                "Chỉ dùng kết quả trước ngày đích: tần suất cấp tiên nghiệm cho Bayes/Markov/đồ thị trễ; mạng hai tầng đọc đặc trưng chuỗi và ngữ cảnh quá khứ.",
                "Mỗi tác tử phát độ tin × điểm thô + (1 − độ tin) × mức nền; độ tin = clip(20·s, 0, 1), s là kỹ năng thẩm định so với mức nền.",
                "Trọng số Hedge học từ Brier của dự báo thật đã đóng băng; η và độ quên chọn bằng replay chỉ các kỳ đã có kết quả.",
                "Xác suất công bố giữ nguyên; xác suất ứng viên = tổng xác suất các tác tử theo trọng số. Hai cột có vai trò riêng.",
                "Năm số xếp theo phần của ba tác tử, không tính xác suất đang công bố; phần ấy bằng nhau thì xếp theo điểm thô.",
                "Khoảng hiệu chuẩn là xấp xỉ theo nhóm xác suất và SE khối 7 kỳ sau ít nhất 60 kỳ; không phải bảo đảm riêng từng con.",
            ])),
            _sec_heading("Kết luận cho kỳ kế tiếp", "Kết luận cho kỳ kế tiếp", _ev([_NULL, _ket_qua(f)], [
                "Xếp từng con 00–99 vào ba tầng theo luật ở khối «Luật ba tầng», rồi đếm số con ở tầng Cao · Trung bình · Thấp/nhiễu.",
                "«Thành phần mạnh nhất» là tin cậy lớn nhất của ba họ Bayes, Markov, cầu trên cả 100 con.",
                "Thẻ Đối chứng: số lịch sử công bằng đã giả lập, số kỳ mỗi lịch sử, và số kỳ thật trong sổ.",
            ])),
            _sec_heading("Luật ba tầng", "Luật ba tầng", _ev([_NULL], [
                "Tin cậy của một thành phần = tỉ lệ lịch sử công bằng mà tín hiệu mạnh nhất của cả họ còn yếu hơn nó, tức 1 − p đã hiệu chỉnh cho việc soi nhiều con cùng lúc.",
                "High khi cả ba thành phần vượt ngưỡng cao; Medium khi ít nhất hai thành phần đạt ngưỡng giữa; còn lại Low/Noise.",
                "Các tỉ lệ ở đoạn cuối đếm số lịch sử ngẫu nhiên có ít nhất một con đạt hậu nghiệm Bayes vượt mức ghi bên cạnh.",
            ])),
            _sec_heading("Ma trận suy luận", "Ma trận suy luận", _ev([_NULL, _ket_qua(f), _CAU], [
                "Bayes: hậu nghiệm xác suất về của con ấy cao hơn tỉ lệ nền → tin cậy so với phân phối null.",
                "Markov: điểm z của xác suất về theo đúng trạng thái kỳ trước của con ấy → tin cậy.",
                "Cầu: tỉ lệ trúng của cầu vị trí tốt nhất ghép ra con ấy từ kỳ vừa quay → tin cậy.",
                "Score là thành phần yếu nhất (tầng Cao) hoặc mạnh thứ hai (tầng khác).",
            ])),
            _sec_heading("Các trục cầu kèo so với ngẫu nhiên", "Các trục cầu kèo so với ngẫu nhiên", _ev([_NULL, _ket_qua(f)], [
                "Mỗi trục là một họ tín hiệu; «Thật» là tín hiệu mạnh nhất của họ trên lịch sử thật, so với trung vị của nó trên các lịch sử ngẫu nhiên.",
                "p = tỉ lệ lịch sử công bằng có tín hiệu mạnh nhất của họ ≥ tín hiệu thật (có sàn vì số lịch sử hữu hạn).",
                "Soi k họ cùng lúc nên ngưỡng Bonferroni là 0,05 / k; chỉ dòng có p dưới ngưỡng ấy mới là khác ngẫu nhiên.",
            ])),
            _sec_heading("Kiểm ngoài mẫu", "Kiểm ngoài mẫu", _ev([_ket_qua(f)], [
                "Chọn nhóm tín hiệu mạnh nhất (10 con Bayes, 10 con Markov, 50 cặp, 20 cầu…) chỉ trên các kỳ 2015–2023; cột «Trong mẫu» là tỉ lệ trúng của nhóm ấy trên chính các kỳ đã dùng để chọn.",
                "Chấm đúng tín hiệu ấy trên các kỳ từ 2024 tới nay (số trúng / số lần), so với tỉ lệ nền.",
                "z = Σ(trúng − kỳ vọng theo nền) / căn của tổng bình phương độ lệch từng kỳ — phương sai ước lượng theo từng kỳ quay vì các lượt trúng trong một kỳ không độc lập; |z| < 2 nghĩa là không phân biệt được với nền.",
            ])),
            _sec_heading("Giả thuyết kỳ quay bị sắp đặt", "Giả thuyết kỳ quay bị sắp đặt", _ev([_NULL, _ket_qua(f)], [
                "Mỗi dòng là một dấu vết có thể khai thác; số đo tính trên kết quả công bố thật.",
                "Dòng χ² lấy p từ phân phối χ² với số bậc tự do ghi kèm; hai dòng đếm «né» lấy p Monte Carlo hai phía trên các lịch sử công bằng, không nhỏ hơn 1/(N + 1).",
                "p (Holm) hiệu chỉnh Holm cho cả bốn dấu vết kiểm cùng lúc.",
            ])),
            _sec_heading("Rủi ro / lợi nhuận", "Rủi ro / lợi nhuận", _ev([_MO_PHONG_RUI_RO], [
                "Giả lập 10 000 kỳ kế tiếp, mỗi kỳ 27 giải rút đều trong 00–99 (hạt giống theo ngày đích); không dùng mô hình nào.",
                "Đếm số con trong nhóm 10 con LOTO đang công bố có về ở mỗi kỳ giả lập → tỉ lệ ở bảng; trung bình lượt về mỗi kỳ.",
                "Hoà vốn: mỗi con kỳ vọng 27/100 lượt về mỗi kỳ, nên mức trả phải ≥ 100/27 ≈ 3,70 lần tiền đặt cho mỗi lượt về; Đặc Biệt một giải, xác suất 1/100, hoà vốn 100 lần.",
            ])),
            _sec_heading("Vòng phản hồi", "Vòng phản hồi", _ev([_cham(f), _du_bao(f)], [
                "Chấm vector xác suất đã công bố trước kỳ quay với kết quả thật; cặp số là điểm mô hình / điểm dự báo hằng số.",
                "Bộ theo dõi báo động khi kỹ năng ngoài mẫu rời vùng 0 theo HƯỚNG NÀO CŨNG VẬY (z = 3, cửa sổ 60 kỳ).",
            ])),
            _sec_heading("Giả thuyết đang kiểm tiến cứu: tổng – bóng – chạm", "Giả thuyết tổng – bóng – chạm", _ev([_ket_qua(f)], [
                "Năm quy tắc đăng ký ngày 05-10-2026, chấm từ kỳ 06-10-2026 và kết luận trên 180 kỳ đầu; quy tắc và tham số không được sửa sau khi đăng ký.",
                "«Chọn bừa» là xác suất trúng của một bộ ngẫu nhiên cùng cỡ ở đúng những kỳ ấy; p là đuôi Poisson–nhị thức một phía, hiệu chỉnh Holm cho năm quy tắc, so với α = 0,01.",
                "Cột hồi cứu đo trên các kỳ trước ngày đăng ký, chỉ để đối chiếu; bộ số cuối thẻ là cách các quy tắc đọc kỳ mới nhất.",
            ])),
            _sec_heading("Giả thuyết đang kiểm tiến cứu: đuôi nóng", "Giả thuyết đuôi nóng", _ev([_ket_qua(f)], [
                "Giả thuyết đăng ký ngày 28-09-2026, TRƯỚC khi có dữ liệu kiểm: chạy từ kỳ 29-09-2026, 180 kỳ, kiểm một phía α = 0,01.",
                "Tham số không được sửa sau khi đăng ký; số trên thẻ là tiến độ và kết quả tích luỹ tới kỳ gần nhất.",
            ])),
        ]),
        "research-lab.html": (_ev([_ket_qua(f)], [
            "Đọc các báo cáo nghiên cứu dựng từ sổ kết quả đã lưu.",
            "Mỗi khối trên trang có cách tính riêng, ghi trong khối ấy; không khối nào nối vào bộ dự báo vận hành.",
        ]), [
            _sec(".rl-hero-stats", "Phạm vi báo cáo chẩn đoán", _ev([_ket_qua(f)], [
                "Số kỳ và ngày đầu/cuối lấy từ báo cáo chẩn đoán khoa học; đây là phạm vi mẫu đã được kiểm định.",
                "Nếu báo cáo thiếu, hiển thị dấu gạch hoặc chưa có báo cáo; không suy ra mẫu bằng không.",
            ])),
            _sec(".rl-overview", "Tường lửa vị trí · tóm tắt kiểm định", _ev([_ket_qua(f)], [
                "Giả thuyết vị trí và số qua FDR trên tập huấn luyện cộng hai chế độ LOTO và Đặc Biệt của cùng báo cáo tường lửa.",
                "Kỳ giữ lại chỉ lấy số kỳ của chế độ LOTO, không cộng hai chế độ vì chúng có thể dùng cùng ngày.",
                "Đủ điều kiện là tổng số giả thuyết đạt tiêu chí tường lửa ở hai chế độ; vẫn cần xem xét độc lập, chưa tự động đưa vào vận hành.",
                "Ngày báo cáo ghi riêng trên khối này; số liệu không phải tiến độ xử lý trực tiếp.",
            ])),
            _sec(".rl-metrics", "Tóm tắt các họ giả thuyết", _ev([_ket_qua(f)], [
                "Mỗi thẻ đếm số giả thuyết của một họ và số giả thuyết qua cổng của họ ấy (cổng ghi ngay trên thẻ: đủ điều kiện vận hành, cổng nghiên cứu, hay FDR < 0,05).",
                "Thẻ cầu bóng so độ nâng tốt nhất trên tập huấn luyện với trung bình độ nâng tốt nhất khi dịch vòng chuỗi kết quả theo thời gian; p = tỉ lệ lượt dịch vòng có độ nâng tốt nhất ≥ thật.",
                "Thẻ Đặc Biệt → LOTO: hai số cuối Đặc Biệt kỳ gần nhất, số ô có điều kiện và số ô có q < 0,05.",
            ])),
            _sec_heading("Chẩn đoán tính ngẫu nhiên", "Chẩn đoán tính ngẫu nhiên", _ev([_ket_qua(f)], [
                "Mỗi dòng là một phép kiểm định trên toàn bộ lịch sử: thống kê và p thô.",
                "q là p đã hiệu chỉnh Benjamini–Hochberg FDR trên nhóm phép kiểm chính; «Có» khi q < 0,05.",
            ])),
            _sec_heading("Gan tổng / chạm", "Gan tổng / chạm", _ev([_ket_qua(f), _LOTO], [
                "Thống kê mô tả, không phải phép kiểm và không dùng làm xác suất.",
                "Chạm d: số ngày kể từ kỳ gần nhất có một LOTO chứa chữ số d (hàng chục hoặc đơn vị). Tổng s: như vậy với LOTO có tổng hai chữ số bằng s (0–18, không lấy mod 10).",
                "«Lần cuối» là ngày của kỳ ấy; bảng xếp từ gan dài nhất xuống.",
            ])),
            _sec_heading("Kiểm tra tương thích cũ", "Kiểm tra tương thích cũ", _ev([_ket_qua(f)], [
                "Các kiểm định từ phiên bản cũ, giữ riêng vì chúng hỏi câu hỏi thống kê khác bộ kiểm hiện đại.",
                "Mỗi dòng ghi thống kê, p và phương pháp; dòng ACF đếm số độ trễ đã kiểm và số độ trễ có FDR < 0,05.",
            ])),
            _sec_heading("Đặc Biệt", "Đặc Biệt → LOTO ngày kế", _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Chỉ dùng cặp ngày lịch liên tiếp có hai số cuối Đặc Biệt hôm trước đúng bằng số ghi ở tiêu đề.",
                "Có về / số kỳ = số lần con ấy về LOTO ngày kế trên số cặp ngày như vậy; tỉ lệ thô là thương của hai số; nền là tỉ lệ có về của chính con ấy sau mọi Đặc Biệt.",
                *_SAU_CO,
            ])),
            _sec_heading("Cầu bóng", "Cầu bóng trên 107 ô chữ số", _ev([_ket_qua(f), _CAU], [
                "Chọn các đường cầu có độ nâng cao nhất trên tập huấn luyện; q là BH-FDR chỉ trên tập huấn luyện.",
                "Chấm lại đúng những đường ấy trên tập kiểm định rồi tập giữ lại theo thời gian, chưa từng dùng để chọn; độ nâng = tỉ lệ trúng / tỉ lệ nền.",
            ])),
            _sec_heading("Phòng chiến lược", "Phòng chiến lược", _ev([_ket_qua(f)], [
                "Mỗi chiến lược chọn số bằng một luật cố định, không học gì từ dữ liệu, nên được chấm trên mọi kỳ của sổ sau 181 kỳ đầu. «Chọn bừa» là số lần trúng kỳ vọng khi quay công bằng; độ nâng = trúng / chọn bừa.",
                "p là xác suất chính xác để một lịch sử quay công bằng trúng nhiều đến thế; q là BH-FDR trên 20 chiến lược của bảng. «ĐẠT» khi q ≤ 0,01, độ nâng ≥ 1,03, hiệu ứng đủ lớn và phần tư kỳ gần nhất cũng hơn chọn bừa — vẫn chưa phải đủ điều kiện vận hành.",
                "«25% kỳ cuối» không dùng để kết luận: khoảng ấy trượt mỗi ngày, nên một luật vô ích cũng có lúc trông đẹp.",
            ])),
            _sec_heading("Họ vị trí chéo độ trễ", "Họ vị trí chéo độ trễ", _ev([_ket_qua(f), _CAU], [
                "Mỗi quy tắc ghép chữ số ở vị trí A (trễ A ngày) với vị trí B (trễ B ngày; «—» là không dùng) bằng phép biến đổi ghi ở cột đầu, rồi so với LOTO hoặc giải Đặc Biệt của kỳ sau.",
                "Bảng xếp theo p ở tập huấn luyện. Độ nâng ở tập kiểm định và tập giữ lại là của chính quy tắc ấy trên các kỳ về sau, không dùng để xếp hạng.",
                "«CẦN XEM XÉT» khi q (BH-FDR, tập huấn luyện) ≤ 0,05 và độ nâng ở cả hai tập sau ≥ 1,03 — chỉ là đáng xem tiếp, không nối vào vận hành.",
            ])),
            _sec_heading("Đài quay miền Bắc · lồng cầu", "Đài quay miền Bắc · lồng cầu và phát hiện thay đổi",
                         _ev([_ket_qua(f)], [
                "Mỗi dòng là một dãy kỳ: của một đài theo lịch luân phiên có hiệu lực ngày quay, hoặc «Toàn miền Bắc» gộp mọi kỳ (mọi đài dùng chung một lần quay).",
                "Lồng là cột chữ số của mỗi giải (đơn vị, chục, trăm, nghìn, chục nghìn); p của phép χ² đều trên 5 lồng × 10 chữ số, trong ngoặc là p sau Holm trên mọi dãy.",
                "Phát hiện thay đổi: e-detector cộng các quá trình e bắt đầu ở từng kỳ, ước lượng lồng chỉ từ các kỳ trước và quên dần; ngưỡng chặn xác suất báo nhầm của cả họ trong 38 năm ở 1%.",
                "Câu đầu thẻ in từ chính tệp số đo; một đợt báo động là lý do kiểm lại dữ liệu, không phải tín hiệu dự báo.",
            ])),
            _sec_heading("Đài quay miền Bắc · kết quả", "Đài quay miền Bắc · kết quả có khác theo đài không",
                         _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Năm thống kê, mỗi thống kê gom theo đài và theo thứ: p bằng hoán vị nhãn giữa các kỳ (1 999 lần), giữ nguyên mọi phụ thuộc trong một kỳ; Holm trên cả họ 10 phép kiểm.",
                "Xác suất riêng từng đài co về tần suất gộp (Bayes thực nghiệm), chấm walk-forward: mỗi kỳ chỉ dùng các kỳ trước nó; z so với tần suất gộp.",
                "Mô hình lồng thích nghi chỉ bật khi bộ phát hiện đang báo động ở kỳ trước; z so với xác suất hằng số. «Có» ở cột cuối chỉ khi thắng ngoài mẫu với z ≥ 2,326.",
            ])),
            _sec_heading("Bộ máy Bayes theo đoạn", "Bộ máy Bayes theo đoạn · lồng chục và lồng đơn vị",
                         _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Mỗi lồng (chữ số cuối và áp cuối của 27 giải) là đa thức trong một đoạn máy quay ổn định, tiên nghiệm Dirichlet tâm ở phân bố đều; phát hiện điểm đổi Bayes trực tuyến tính hậu nghiệm trên độ dài đoạn.",
                "Sáu chuyên gia (ba độ co × hai tốc độ đổi) và chính dự báo đều được trộn bằng chia sẻ cố định: tổng log-loss chữ số không bao giờ kém dự báo đều quá ln 2 cộng 0,0005 nat mỗi kỳ.",
                "Chấm walk-forward: dự báo cho mỗi kỳ chỉ đọc các kỳ trước nó; số dương là mô hình hơn dự báo đều. Tham số chọn sau khi đã thấy đợt 2024 nên điểm hồi cứu chỉ là mô tả.",
                "Dòng tiến cứu chỉ chấm kỳ sau ngày đăng ký với tham số đóng băng; e vượt 10² là bằng chứng ở mức 1%. Mô hình chạy bóng, không đổi xác suất công bố.",
            ])),
            _sec_heading("Tường lửa nghiên cứu", "Tường lửa nghiên cứu", _ev([_ket_qua(f)], [
                "Mô tả quy trình chung: quét 27 × 27 vị trí giải cho hai họ đuôi–đuôi và đầu–đuôi, rồi chia huấn luyện / kiểm định / giữ lại theo thời gian.",
                "FDR chỉ áp trên tập huấn luyện; phép kiểm thực tế dịch vòng với thống kê cực đại kiểm soát việc dò dữ liệu trên cả họ.",
            ])),
        ]),
        "tao-phoi-tuan.html": (_ev([_ket_qua(f), _DAC_BIET], ["Lấy giải Đặc Biệt đã lưu, xếp Thứ Hai → Chủ Nhật theo tuần.", "Tách 3 chữ số đầu và 2 chữ số cuối theo tuỳ chọn của phôi."]), []),
        "tao-dan.html": (_ev([_ket_qua(f), _LOTO, _DAC_BIET], [
            "Lọc theo đầu, đuôi, tổng, chạm, bộ số, ghép chạm và dàn mẫu chỉ tính trên 100 số 00–99, không đọc sổ kết quả.",
            "«Loại theo thống kê» đọc sổ kết quả đã lưu: lô gan từ 10 kỳ, lô về hai kỳ liền, Đặc Biệt gan từ 150 kỳ, và "
            "gan của đầu, đuôi, tổng, chạm hai số cuối Đặc Biệt theo ngưỡng của chế độ đang chọn.",
            "Ghép hai dàn, mức số, dàn 3D/4D và bộ xiên tính lại trong trình duyệt từ dàn đang nhập.",
            "Dàn chỉ là một tập số: chọn theo cách nào thì mỗi số vẫn có cùng xác suất về trong một kỳ quay công bằng.",
        ]), []),
        "xu-huong-dac-biet.html": (_ev([_ket_qua(f), _DAC_BIET], [
            "Đọc giải Đặc Biệt của mọi kỳ đã lưu và tách năm chữ số, từ hàng chục nghìn tới hàng đơn vị.",
            "Ô của chữ số chưa về ghi số kỳ tính tới lần về gần nhất trước đó, đếm trên toàn sổ chứ không dừng ở mép bảng.",
            "Tần số, không xuất hiện lâu nhất, trung bình không xuất hiện = (số kỳ − số lần về) ÷ (số lần về + 1) và liên tiếp "
            "tối đa tính trên đúng số kỳ đang chọn.",
            "Mỗi chữ số có xác suất 1/10 ở mỗi vị trí khi quay công bằng; bảng chỉ mô tả lịch sử.",
        ]), []),
        "dan-dac-biet.html": (_ev([_ket_qua(f), _DAC_BIET], [
            "Mỗi phương pháp chấm điểm 100 số hai số cuối Đặc Biệt từ tần suất 30/100/365 kỳ, gan, thứ trong tuần và gan của "
            "đầu, đuôi, tổng, chạm; dàn là các số điểm cao nhất ở mỗi cỡ.",
            "Đi tiến: dàn của mỗi kỳ chỉ dùng các kỳ quay trước nó, rồi so số lần trúng với chọn bừa cùng cỡ dàn (p hai phía; "
            "dàn đổi cỡ theo kỳ dùng phân phối Poisson-nhị thức).",
            "Chuỗi trượt dài nhất so với chọn bừa cùng cỡ; Holm hiệu chỉnh riêng số lần trúng và chuỗi trượt trên mọi cặp "
            "phương pháp × cỡ dàn.",
            "Kết luận đầu trang in từ p sau Holm của phép đi tiến. Dàn không vào tổ hợp xác suất; dàn 36 số của mỗi phương pháp "
            "được khoá vào sổ phỏng đoán trước giờ quay và trang Live chấm từng kỳ.",
        ]), []),
        "tu-hoc.html": (_ev([_ket_qua(f), _LOTO, _DAC_BIET], [
            "Trước mỗi kỳ, mỗi căn cứ chấm điểm 100 số chỉ bằng các kỳ đã quay; điểm được chuẩn hoá trong từng kỳ.",
            "Hiệu ứng của một căn cứ là mức nó đẩy xác suất của số điểm cao lên; ước lượng từ mọi số của mọi kỳ, khoảng 95% dùng "
            "được ở mọi thời điểm.",
            "Bằng chứng chỉ tính trên kỳ quay sau ngày bộ học bắt đầu, với ngưỡng e đặt trước cho từng căn cứ và giả thuyết.",
        ]), [
            _sec_heading("Kiến thức tích luỹ", "Kiến thức tích luỹ · từng căn cứ chọn số", _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Tỉ lệ về của mười số đứng đầu suy ra từ hiệu ứng đo trên cả 100 số, không đếm riêng mười số ấy.",
                "«Đã rõ» khi cả khoảng 95% nằm trong ±5% quanh mức chọn bừa; biểu đồ là nửa bề rộng trung vị của các khoảng ấy qua "
                "từng năm.",
                "«Đáng theo dõi» khi z trên toàn lịch sử vượt ngưỡng Holm của mọi căn cứ cùng loại.",
            ])),
            _sec_heading("Giả thuyết tự tìm", "Giả thuyết tự tìm · ghi nhận rồi mới chấm", _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Ứng viên là tích của hai căn cứ khác nhóm, hoặc một căn cứ chỉ tính riêng một thứ trong tuần.",
                "Mỗi kỳ ghi nhận nhiều nhất một ứng viên có |z| từ 2,5 trên quá khứ; định nghĩa, chiều và ngày ghi nhận được đóng băng.",
                "«Không giữ được» khi hiệu ứng trên các kỳ sau khác hẳn lúc ghi nhận và không còn đáng kể.",
            ])),
            _sec_heading("Kinh nghiệm", "Kinh nghiệm · kết quả đẹp giữ được bao lâu", _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Mỗi năm chọn hai mươi ứng viên có |z| lớn nhất tính tới hôm ấy, rồi đo lại chính chúng trên năm sau.",
                "Phần còn giữ là hệ số hồi quy của hiệu ứng năm sau theo hiệu ứng lúc chọn; quay công bằng thì quanh 0.",
            ])),
            _sec_heading("Dự báo của bộ học", "Dự báo của bộ học · trộn theo thành tích", _ev([_ket_qua(f), _LOTO, _DAC_BIET], [
                "Mỗi căn cứ và giả thuyết là một chuyên gia; trọng số nhân theo xác suất nó gán cho kết quả đã về, và luôn giữ phần "
                "cho dự báo đều.",
                "Chấm đi tiến: dự báo cho mỗi kỳ chỉ dùng trọng số có trước kỳ ấy. Mức thua dự báo đều bị chặn trên bởi một cận tính trước.",
                "Bộ học chạy bóng: không đổi xác suất công bố của tổ hợp.",
            ])),
        ]),
    }


def registry(page_name: str, data_dir: Path | None = None) -> dict:
    f = facts(str(data_dir or ROOT / "data"))
    page, sections = _catalog(f).get(page_name, (_thong_ke(f), []))
    return {"schema": SCHEMA_VERSION, "page": page, "sections": sections, "values": {}}


def covered_pages() -> set[str]:
    return set(_catalog({}).keys())


def registry_json(page_name: str, data_dir: Path | None = None) -> str:
    return json_for_html_script(registry(page_name, data_dir))


def _pct(x: float) -> str:
    return f"{x * 100:.3f}%".replace(".", ",")


def _vi(x: float, digits: int = 3) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


_SAN_TRUST_CU = 0.35


def _trust_policy(row: dict) -> str:
    from ml.ml_train import TRUST_POLICY_VERSION

    version = pd.to_numeric(pd.Series([row.get("trust_policy_version")]), errors="coerce").iloc[0]
    if not pd.isna(version):
        return "current" if int(version) == TRUST_POLICY_VERSION else "legacy"
    trust = pd.to_numeric(pd.Series([row.get("model_trust")]), errors="coerce").iloc[0]
    return "current" if not pd.isna(trust) and float(trust) < _SAN_TRUST_CU else "unknown"


def ml_row_evidence(df: pd.DataFrame, mode: str, data_dir: Path | None = None) -> list[tuple[str, dict]]:
    f = facts(str(data_dir or ROOT / "data"))
    label = "LOTO" if mode == "loto" else "Đặc Biệt"
    out: list[tuple[str, dict]] = []
    needed = {"number", "prob", "raw_model_prob", "model_trust"}
    if df.empty or not needed.issubset(df.columns):
        return out
    for row in df.to_dict("records"):
        n, p, raw, trust = int(row["number"]), float(row["prob"]), float(row["raw_model_prob"]), float(row["model_trust"])
        steps = [f"Thành phần ML cho số {n:02d} xác suất thô {_pct(raw)}."]
        norm = ", rồi chuẩn hoá để 100 số cộng lại 100%" if mode == "de" else ""
        if trust <= 0.0:
            steps.append(f"Độ tin model_trust = 0 (không có kỹ năng thẩm định): mọi số nhận tỉ lệ nền{norm}: p = {_pct(p)}.")
        elif trust >= 1.0:
            steps.append(f"Độ tin model_trust = 1: dùng xác suất thô{norm}: p = {_pct(p)}.")
        elif mode == "loto":
            base = (p - trust * raw) / (1.0 - trust)
            steps.append(
                f"Co về tỉ lệ nền: p = trust·thô + (1 − trust)·nền = {_vi(trust)} × {_pct(raw)} + "
                f"{_vi(1 - trust)} × {_pct(base)} = {_pct(p)}."
            )
        else:
            steps.append(
                f"Co về tỉ lệ nền với trust = {_vi(trust)}, rồi chuẩn hoá để 100 số cộng lại 100%: "
                f"p = {_pct(p)}."
            )
        if "quality_pass" in row:
            passed = str(row["quality_pass"]).strip().lower() in {"true", "1"}
            steps.append(
                "Lần học này có kỹ năng dương trên khối thẩm định chưa chạm."
                if passed
                else "Lần học này không có kỹ năng dương trên khối thẩm định chưa chạm (quality_pass = False)."
            )
        steps.append(f"Độ tin cậy hiển thị bên dưới chính là model_trust = {_vi(trust)}.")
        policy = _trust_policy(row)
        if policy == "legacy":
            steps.append(
                "Tệp dự báo này được tạo theo luật trust CŨ (sàn 0,35 — vẫn trộn 35% mô hình thô "
                "khi không có kỹ năng), đã bỏ ngày 03-10-2026. Theo luật hiện hành, độ tin bằng "
                "20 × kỹ năng thẩm định và bằng 0 khi không có kỹ năng; lượt học lại kế tiếp "
                "sẽ thay tệp này."
            )
        elif policy == "unknown":
            steps.append(
                "Tệp dự báo này không ghi phiên bản luật trust, nên không xác định được độ tin "
                "trên do luật hiện hành (20 × kỹ năng thẩm định) hay luật cũ có sàn 0,35 tính ra."
            )
        steps.append(_GHI_CHU_DU_BAO)
        out.append((
            f"ml-{mode}-{n:02d}",
            {
                "title": f"Số {n:02d} · ML {label}",
                "sources": [_ml(mode), _du_bao(f), _cham(f)],
                "reasoningTrace": {"steps": steps, "confidenceScore": max(0.0, min(1.0, trust))},
            },
        ))
    return out


def tag_rows(table_html: str, ids: list[str], cols: tuple[int, ...] = ()) -> str:
    start = table_html.find("<tbody")
    if start < 0 or not ids:
        return table_html
    head, body = table_html[:start], table_html[start:]
    queue = iter(ids)

    def put(match: re.Match[str]) -> str:
        ident = next(queue, None)
        if ident is None:
            return match.group(0)
        limit = f' data-evidence-cols="{",".join(map(str, cols))}"' if cols else ""
        return f'<tr data-evidence-row="{ident}"{limit}'

    return head + re.sub(r"<tr(?=[\s>])", put, body)


def values_block(entries: list[tuple[str, dict]]) -> str:
    if not entries:
        return ""
    return f'<script type="application/json" data-app-evidence-values>{json_for_html_script(dict(entries))}</script>'
