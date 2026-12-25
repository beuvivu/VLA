from __future__ import annotations

import csv
import logging
import operator
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time as dtime
from pathlib import Path
from typing import Final, Protocol

from bs4 import BeautifulSoup

from core.dtos import Result

logger = logging.getLogger(__name__)

EXPECTED_WIDTHS = {
    "special": 5,
    "prize1": 5,
    "prize2": 5,
    "prize3": 5,
    "prize4": 4,
    "prize5": 4,
    "prize6": 3,
    "prize7": 2,
}
EXPECTED_COUNTS = {
    "special": 1,
    "prize1": 1,
    "prize2": 2,
    "prize3": 6,
    "prize4": 4,
    "prize5": 6,
    "prize6": 3,
    "prize7": 4,
}
PRIZE_ORDER = ["special", "prize1", "prize2", "prize3", "prize4", "prize5", "prize6", "prize7"]


class HttpClient(Protocol):
    def get(self, url: str, timeout: int | float = ...) -> object: ...


class Source(Protocol):
    name: str

    def fetch(self, selected_date: date, http: HttpClient) -> Result | None: ...

    def fetch_partial(self, selected_date: date, http: HttpClient, *, live: bool = False) -> dict[str, list[str]]: ...


def _get_status_code(resp: object) -> int | None:
    return getattr(resp, "status_code", None)


def _get_text(resp: object) -> str:
    return getattr(resp, "text", "")


def _ascii_fold(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return value.replace("Đ", "D").replace("đ", "d").lower().strip()


_LABEL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("special", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:db|dac\s+biet)\b")),
    ("prize1", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:nhat|1)\b")),
    ("prize2", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:nhi|2)\b")),
    ("prize3", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:ba|3)\b")),
    ("prize4", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:tu|4)\b")),
    ("prize5", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:nam|5)\b")),
    ("prize6", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:sau|6)\b")),
    ("prize7", re.compile(r"^(?:(?:giai|g)[.\s]*)?(?:bay|7)\b")),
]


def _label_key(line: str) -> str | None:
    folded = _ascii_fold(line)
    for key, pattern in _LABEL_PATTERNS:
        if pattern.search(folded):
            return key
    return None


def _valid_tokens(text: str, key: str) -> list[str]:
    width = EXPECTED_WIDTHS[key]
    return re.findall(rf"(?<!\w)[0-9]{{{width}}}(?!\w)", text)


def _valid_prize_token(value: object, key: str) -> str | None:
    token = str(value).strip()
    width = EXPECTED_WIDTHS[key]
    return token if re.fullmatch(rf"[0-9]{{{width}}}", token) is not None else None


_LINE_TOKEN = re.compile(r"[0-9]+|[^\s0-9,;|]+")


def _value_line_tokens(line: str, key: str) -> list[str] | None:
    width = EXPECTED_WIDTHS[key]
    values: list[str] = []
    for token in _LINE_TOKEN.findall(line):
        if not (token.isascii() and token.isdigit()) or len(token) != width:
            return None
        values.append(token)
    return values


def _prize_row_values(lines: list[str], label_idx: int, stop_idx: int, key: str) -> list[str]:
    values = _valid_tokens(lines[label_idx], key)
    for idx in range(label_idx + 1, stop_idx):
        row = _value_line_tokens(lines[idx], key)
        if row is None:
            break
        values.extend(row)
    return values[: EXPECTED_COUNTS[key]]


BOARD_DATE_LINES: Final[int] = 20
_PRINTED_DATE = re.compile(r"(?<![0-9])([0-9]{1,2})[-/]([0-9]{1,2})[-/](20[0-9]{2})(?![0-9])")
STALE_PAGE_REASON: Final[str] = "nguồn còn hiện kỳ trước"


class StalePage(Exception):
    def __init__(self, shown: date) -> None:
        super().__init__(STALE_PAGE_REASON)
        self.shown = shown


def printed_date(line: str) -> date | None:
    found: set[date] = set()
    for day, month, year in _PRINTED_DATE.findall(line):
        try:
            found.add(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return found.pop() if len(found) == 1 else None


def _board_date(lines: list[str], board_idx: int, floor_idx: int) -> date | None:
    for idx in range(board_idx - 1, max(floor_idx, board_idx - BOARD_DATE_LINES) - 1, -1):
        shown = printed_date(lines[idx])
        if shown is not None:
            return shown
    return None


def received_values(prize_map: dict[str, list[str]]) -> int:
    return sum(len(prize_map.get(key, [])) for key in PRIZE_ORDER)


def extract_partial_prize_map(text: str, selected_date: date | None = None) -> dict[str, list[str]]:
    soup = BeautifulSoup(text or "", "lxml")
    lines = [re.sub(r"\s+", " ", line).strip() for line in soup.get_text("\n", strip=True).splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return {k: [] for k in PRIZE_ORDER}

    labels: list[tuple[int, str]] = []
    for idx, line in enumerate(lines):
        key = _label_key(line)
        if key is not None:
            labels.append((idx, key))

    if not labels:
        return {k: [] for k in PRIZE_ORDER}

    candidates: list[tuple[date | None, dict[str, list[str]]]] = []
    special_positions = [n for n, (_, key) in enumerate(labels) if key == "special"]
    if not special_positions:
        special_positions = [0]

    floor_idx = 0
    shown: date | None = None
    for label_pos in special_positions:
        prize_map: dict[str, list[str]] = {k: [] for k in PRIZE_ORDER}
        seen_order = -1
        board_idx = labels[label_pos][0]
        same_board = label_pos > 0 and labels[label_pos - 1][1] == "special"
        shown = _board_date(lines, board_idx, floor_idx) or (shown if same_board else None)
        floor_idx = board_idx + 1
        for pos in range(label_pos, len(labels)):
            line_idx, key = labels[pos]
            key_order = PRIZE_ORDER.index(key)
            if pos > label_pos and key == "special":
                break
            if key_order < seen_order:
                break
            seen_order = max(seen_order, key_order)
            next_idx = labels[pos + 1][0] if pos + 1 < len(labels) else len(lines)
            values = _prize_row_values(lines, line_idx, next_idx, key)
            if values:
                prize_map[key] = values
            next_key = labels[pos + 1][1] if pos + 1 < len(labels) else None
            if key == "prize7" and (prize_map["prize7"] or next_key != "prize7"):
                break
        candidates.append((shown, prize_map))

    def score(candidate: dict[str, list[str]]) -> tuple[int, int]:
        complete_fields = sum(len(candidate[k]) == EXPECTED_COUNTS[k] for k in PRIZE_ORDER)
        return received_values(candidate), complete_fields

    boards = [prize_map for _, prize_map in candidates]
    if selected_date is not None:
        asked = [prize_map for day, prize_map in candidates if day == selected_date]
        others = [day for day, prize_map in candidates
                  if day not in (None, selected_date) and received_values(prize_map)]
        if others and not asked:
            raise StalePage(max(others))
        boards = asked or boards
    return max(boards, key=score) if boards else {k: [] for k in PRIZE_ORDER}


def _parse_result_from_prize_map(selected_date: date, *, prize_map: dict[str, list[str]]) -> Result | None:
    def full(key: str) -> list[int] | None:
        vals: list[str] = []
        for raw_value in prize_map.get(key, []):
            token = _valid_prize_token(raw_value, key)
            if token is not None:
                vals.append(token)
        if len(vals) < EXPECTED_COUNTS[key]:
            return None
        return [int(v) for v in vals[: EXPECTED_COUNTS[key]]]

    p = {key: full(key) for key in PRIZE_ORDER}
    if any(p[key] is None for key in PRIZE_ORDER):
        return None

    special = p["special"]
    prize1 = p["prize1"]
    prize2 = p["prize2"]
    prize3 = p["prize3"]
    prize4 = p["prize4"]
    prize5 = p["prize5"]
    prize6 = p["prize6"]
    prize7 = p["prize7"]
    if not all((special, prize1, prize2, prize3, prize4, prize5, prize6, prize7)):
        raise RuntimeError("validated prize map unexpectedly contains an empty prize")

    return Result(
        date=selected_date,
        special=special[0],
        prize1=prize1[0],
        prize2_1=prize2[0], prize2_2=prize2[1],
        prize3_1=prize3[0], prize3_2=prize3[1], prize3_3=prize3[2],
        prize3_4=prize3[3], prize3_5=prize3[4], prize3_6=prize3[5],
        prize4_1=prize4[0], prize4_2=prize4[1], prize4_3=prize4[2], prize4_4=prize4[3],
        prize5_1=prize5[0], prize5_2=prize5[1], prize5_3=prize5[2],
        prize5_4=prize5[3], prize5_5=prize5[4], prize5_6=prize5[5],
        prize6_1=prize6[0], prize6_2=prize6[1], prize6_3=prize6[2],
        prize7_1=prize7[0], prize7_2=prize7[1], prize7_3=prize7[2], prize7_4=prize7[3],
    )


MAX_PAGE_BYTES: Final[int] = 8 * 1024 * 1024


def _declared_length(resp: object) -> int | None:
    headers = getattr(resp, "headers", None)
    if headers is None or not hasattr(headers, "get"):
        return None
    try:
        return int(headers.get("Content-Length"))
    except (TypeError, ValueError):
        return None


def _request_page(http: HttpClient, url: str, *, timeout: int = 20) -> str:
    try:
        resp = http.get(url, timeout=timeout)
    except Exception as exc:
        logger.debug("request failed %s: %s", url, exc)
        return ""
    if _get_status_code(resp) != 200:
        return ""

    declared = _declared_length(resp)
    if declared is not None and declared > MAX_PAGE_BYTES:
        logger.warning("bỏ qua trang quá lớn: khai %d byte, trần %d", declared, MAX_PAGE_BYTES)
        return ""

    text = _get_text(resp)
    if len(text) > MAX_PAGE_BYTES:
        logger.warning("bỏ qua trang quá lớn: %d ký tự, trần %d", len(text), MAX_PAGE_BYTES)
        return ""
    return text


class _TextPageSource:
    name = "source"

    def date_url(self, selected_date: date) -> str:
        raise NotImplementedError

    def live_url(self, selected_date: date) -> str:
        return self.date_url(selected_date)

    def date_urls(self, selected_date: date) -> tuple[str, ...]:
        return (self.date_url(selected_date),)

    def live_urls(self, selected_date: date) -> tuple[str, ...]:
        return (self.live_url(selected_date),)

    def select_section(self, html: str, selected_date: date) -> str:
        return html

    def fetch_partial(self, selected_date: date, http: HttpClient, *, live: bool = False) -> dict[str, list[str]]:
        urls = self.live_urls(selected_date) if live else self.date_urls(selected_date)
        empty = {k: [] for k in PRIZE_ORDER}
        best = empty
        best_score = 0
        stale: StalePage | None = None
        for url in urls:
            html = _request_page(http, url, timeout=15 if live else 20)
            if not html:
                continue
            try:
                prize_map = extract_partial_prize_map(self.select_section(html, selected_date), selected_date)
            except StalePage as exc:
                stale = exc
                continue
            score = received_values(prize_map)
            if score > best_score:
                best, best_score = prize_map, score
            if best_score == sum(EXPECTED_COUNTS.values()):
                break
        if best_score == 0 and stale is not None:
            raise stale
        return best

    def fetch(self, selected_date: date, http: HttpClient) -> Result | None:
        prize_map = self.fetch_partial(selected_date, http, live=False)
        return _parse_result_from_prize_map(selected_date, prize_map=prize_map)


@dataclass(frozen=True)
class XosoComVnSource(_TextPageSource):
    name: str = "xoso.com.vn"

    def date_url(self, selected_date: date) -> str:
        return f"https://xoso.com.vn/xsmb-{selected_date:%d-%m-%Y}.html"

    def live_url(self, selected_date: date) -> str:
        return "https://xoso.com.vn/tuong-thuat-mien-bac/xsmb-tructiep.html"


@dataclass(frozen=True)
class MketquaSource(_TextPageSource):
    name: str = "mketqua.net"

    def date_url(self, selected_date: date) -> str:
        return (
            "https://mketqua.net/x%E1%BB%95-s%E1%BB%91-Truy%E1%BB%81n-Th%E1%BB%91ng/"
            f"{selected_date:%d-%m-%Y}.html"
        )

    def live_url(self, selected_date: date) -> str:
        return "https://mketqua.net/xo-so-truyen-thong.php"


@dataclass(frozen=True)
class MinhNgocSource(_TextPageSource):
    name: str = "www.minhngoc.net.vn"

    def date_url(self, selected_date: date) -> str:
        return f"https://www.minhngoc.net.vn/ket-qua-xo-so/mien-bac/{selected_date:%d-%m-%Y}.html"

    def live_url(self, selected_date: date) -> str:
        return "https://www.minhngoc.net.vn/xo-so-truc-tiep/mien-bac.html"


PRIMARY_SOURCE_NAMES: tuple[str, ...] = ("xoso.com.vn",)
FALLBACK_SOURCE_NAMES: tuple[str, ...] = ("mketqua.net", "www.minhngoc.net.vn")

RETIRED_SOURCE_NAMES: tuple[str, ...] = (
    "xosothudo.com.vn",
    "xskt.vn",
    "xosominhngoc.com",
    "xosodaiphat.com",
    "hainhay.net",
)

PRIMARY_COMPLETE_BY: Final[dtime] = dtime(18, 40)

REGIONAL_SOURCE_NAMES: tuple[str, ...] = ("xskt.com.vn",)

HISTORY_API_SOURCE_NAMES: tuple[str, ...] = ("xskt.vn",)

SOURCE_PUBLIC_CODE: dict[str, str] = {
    **{name: f"P{i}" for i, name in enumerate(PRIMARY_SOURCE_NAMES, start=1)},
    **{name: f"F{i}" for i, name in enumerate(FALLBACK_SOURCE_NAMES, start=1)},
}


def public_source_code(source_name: str) -> str:
    return SOURCE_PUBLIC_CODE.get(source_name, "?")


def _source_registry() -> dict[str, Source]:
    return {
        "xoso.com.vn": XosoComVnSource(),
        "mketqua.net": MketquaSource(),
        "www.minhngoc.net.vn": MinhNgocSource(),
    }


def primary_sources() -> list[Source]:
    registry = _source_registry()
    return [registry[name] for name in PRIMARY_SOURCE_NAMES]


def fallback_sources() -> list[Source]:
    registry = _source_registry()
    return [registry[name] for name in FALLBACK_SOURCE_NAMES]


def default_sources() -> list[Source]:
    return primary_sources() + fallback_sources()


SOURCE_INDEPENDENCE_GROUP = {
    "xoso.com.vn": "xoso",
    "mketqua.net": "mketqua",
    "www.minhngoc.net.vn": "minhngoc",
}


def source_independence_key(source_name: str) -> str:
    return SOURCE_INDEPENDENCE_GROUP.get(source_name, source_name)


def source_consensus_partial(
    partials: list[tuple[str, dict[str, list[str]]]],
    *,
    min_agreement: int = 1,
) -> tuple[dict[str, list[str]], dict[str, object]]:
    if isinstance(min_agreement, bool):
        raise ValueError("min_agreement must be an integer >= 1")
    try:
        min_agreement = operator.index(min_agreement)
    except TypeError as exc:
        raise ValueError("min_agreement must be an integer >= 1") from exc
    if min_agreement < 1:
        raise ValueError("min_agreement must be an integer >= 1")
    merged = {k: [] for k in PRIZE_ORDER}
    slot_meta: dict[str, dict[str, object]] = {}
    conflicts: list[str] = []
    verified_slots = 0
    total_slots = sum(EXPECTED_COUNTS.values())

    for key in PRIZE_ORDER:
        for idx in range(EXPECTED_COUNTS[key]):
            values: list[tuple[str, str]] = []
            for source_name, pmap in partials:
                vals = pmap.get(key, [])
                if idx < len(vals):
                    token = _valid_prize_token(vals[idx], key)
                    if token is not None:
                        values.append((source_name, token))
            counts: dict[str, list[str]] = defaultdict(list)
            for source_name, value in values:
                counts[value].append(source_name)

            chosen = ""
            support: list[str] = []
            support_groups: list[str] = []
            ambiguous_tie = False
            if counts:
                observed_values = tuple(values)

                def consensus_score(
                    item: tuple[str, list[str]],
                    observations: tuple[tuple[str, str], ...] = observed_values,
                ) -> tuple[int, int, int]:
                    names = item[1]
                    groups = {source_independence_key(name) for name in names}
                    first_priority = min(
                        i
                        for i, (name, _) in enumerate(observations)
                        if name in names
                    )
                    return len(groups), len(names), -first_priority

                ranked = sorted(counts.items(), key=consensus_score, reverse=True)
                best_value, best_sources = ranked[0]
                best_groups = list(
                    dict.fromkeys(source_independence_key(name) for name in best_sources)
                )
                runner_up_groups = 0
                if len(ranked) > 1:
                    runner_up_groups = len(
                        {source_independence_key(name) for name in ranked[1][1]}
                    )
                    ambiguous_tie = (
                        len(best_groups) >= min_agreement
                        and runner_up_groups == len(best_groups)
                    )

                if len(best_groups) >= min_agreement and not ambiguous_tie:
                    chosen = best_value
                    support = best_sources
                    support_groups = best_groups
                    verified_slots += 1
                else:
                    chosen = values[0][1]
                    support = [values[0][0]]
                    support_groups = [source_independence_key(values[0][0])]
                if len(counts) > 1:
                    conflicts.append(f"{key}[{idx}]")

            if chosen:
                merged[key].append(chosen)
            slot_meta[f"{key}[{idx}]"] = {
                "value": chosen or None,
                "verified": len(support_groups) >= min_agreement and not ambiguous_tie,
                "ambiguous_tie": ambiguous_tie,
                "support": support,
                "support_groups": support_groups,
                "observations": {value: names for value, names in counts.items()},
            }

    received = sum(len(v) for v in merged.values())
    return merged, {
        "received_slots": received,
        "total_slots": total_slots,
        "verified_slots": verified_slots,
        "conflicts": conflicts,
        "slot_meta": slot_meta,
    }


@dataclass(frozen=True)
class SourceObservation:

    name: str
    tier: str
    priority: int
    prize_map: dict[str, list[str]]
    error: str | None = None
    latency_ms: int = 0

    @property
    def usable(self) -> bool:
        return any(self.prize_map.get(key) for key in PRIZE_ORDER)


def independent_group_count(observations: list[SourceObservation]) -> int:
    return len(
        {source_independence_key(o.name) for o in observations if o.usable}
    )


STALE_PAGE_ERROR: Final[str] = f"{StalePage.__name__}: {STALE_PAGE_REASON}"


def shows_previous_draw(
    prize_map: dict[str, list[str]], previous: dict[str, list[str]] | None
) -> bool:
    if not previous:
        return False
    received = 0
    for key in PRIZE_ORDER:
        before = previous.get(key, [])
        for index, value in enumerate(prize_map.get(key, [])):
            if index >= len(before) or value != before[index]:
                return False
            received += 1
    return received > 0


def load_previous_draw(path: Path, *, before: date) -> dict[str, list[str]] | None:
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            rows = [r for r in csv.DictReader(handle) if str(r.get("date", ""))[:10] < before.isoformat()]
    except OSError:
        return None
    if not rows:
        return None
    row = max(rows, key=lambda r: str(r["date"])[:10])

    def column(key: str, index: int) -> str:
        name = key if EXPECTED_COUNTS[key] == 1 else f"{key}_{index}"
        value = str(row.get(name, "") or "").strip()
        return value.zfill(EXPECTED_WIDTHS[key]) if value.isdigit() else value

    return {
        key: [column(key, i) for i in range(1, EXPECTED_COUNTS[key] + 1)] for key in PRIZE_ORDER
    }


def primary_has_failed(
    prize_map: dict[str, list[str]], *, target: date, now: datetime
) -> tuple[bool, str]:
    received = received_values(prize_map)
    if received == 0:
        return True, "nguồn chính không trả giá trị nào"
    deadline = datetime.combine(target, PRIMARY_COMPLETE_BY, tzinfo=now.tzinfo)
    total = sum(EXPECTED_COUNTS.values())
    if received < total and now >= deadline:
        return True, f"đã quá {PRIMARY_COMPLETE_BY:%H:%M} mà nguồn chính mới có {received}/{total}"
    return False, "nguồn chính dùng được"


def fetch_with_failover(
    fetch_one,
    *,
    target: date,
    now: datetime,
    run_batch=None,
    min_agreement: int = 1,
) -> tuple[list[SourceObservation], dict[str, object]]:
    if run_batch is None:
        def run_batch(jobs):
            return [fetch_one(*job) for job in jobs]

    primary_jobs = [
        (source, "primary", index)
        for index, source in enumerate(primary_sources(), start=1)
    ]
    primary = list(run_batch(primary_jobs))
    failed, reason = primary_has_failed(primary[0].prize_map, target=target, now=now)
    witnesses = min_agreement > 1
    if witnesses and not failed:
        reason = f"cần {min_agreement} nhóm độc lập xác nhận"
    log: dict[str, object] = {
        "primary_attempted": len(primary_jobs),
        "primary_failed": failed,
        "fallback_activated": failed or witnesses,
        "reason": reason,
        "fallback_attempted": 0,
    }
    if not log["fallback_activated"]:
        return primary, log

    offset = len(primary_jobs)
    fallback_jobs = [
        (source, "fallback", offset + index)
        for index, source in enumerate(fallback_sources(), start=1)
    ]
    observations = list(run_batch(fallback_jobs))
    log["fallback_attempted"] = len(fallback_jobs)
    log["usable_groups"] = independent_group_count(observations)
    return primary + observations, log


SOURCE_PUBLIC_GROUP_CODE: dict[str, str] = {
    key: f"G{index}"
    for index, key in enumerate(
        dict.fromkeys(
            SOURCE_INDEPENDENCE_GROUP[name]
            for name in (*PRIMARY_SOURCE_NAMES, *FALLBACK_SOURCE_NAMES)
        ),
        start=1,
    )
}


def public_group_code(source_name_or_group: str) -> str:
    key = SOURCE_INDEPENDENCE_GROUP.get(source_name_or_group, source_name_or_group)
    return SOURCE_PUBLIC_GROUP_CODE.get(key, "?")


def anonymise_slot_meta(slot_meta: dict[str, object]) -> dict[str, object]:
    out: dict[str, object] = {}
    for slot, raw in slot_meta.items():
        meta = dict(raw) if isinstance(raw, dict) else {}
        meta["support"] = [public_source_code(n) for n in meta.get("support", [])]
        meta["support_groups"] = [
            public_group_code(g) for g in meta.get("support_groups", [])
        ]
        observations = meta.get("observations", {})
        meta["observations"] = {
            value: [public_source_code(n) for n in names]
            for value, names in (
                observations.items() if isinstance(observations, dict) else []
            )
        }
        out[slot] = meta
    return out


def anonymise_source_status(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for raw in rows:
        row = dict(raw)
        name = str(row.pop("source", ""))
        row.pop("provider_group", None)
        error = row.pop("error", None)
        row["source_code"] = public_source_code(name)
        row["provider_code"] = public_group_code(name)
        row["failed"] = error is not None
        out.append(row)
    return out


def anonymise_snapshot(payload: dict[str, object]) -> dict[str, object]:
    public = dict(payload)
    status = public.get("source_status")
    if isinstance(status, list):
        public["source_status"] = anonymise_source_status(status)
    if "source_priority" in public:
        public["source_priority"] = [
            public_source_code(name)
            for name in (*PRIMARY_SOURCE_NAMES, *FALLBACK_SOURCE_NAMES)
        ]
    slot_meta = public.get("slot_meta")
    if isinstance(slot_meta, dict):
        public["slot_meta"] = anonymise_slot_meta(slot_meta)
    return public


def known_source_domains() -> tuple[str, ...]:
    names = (*PRIMARY_SOURCE_NAMES, *FALLBACK_SOURCE_NAMES, *RETIRED_SOURCE_NAMES)
    groups = tuple(dict.fromkeys(SOURCE_INDEPENDENCE_GROUP.get(n, n) for n in names))
    bare = tuple(n.removeprefix("www.").split(".")[0] for n in names)
    return tuple(dict.fromkeys(names + groups + bare))
