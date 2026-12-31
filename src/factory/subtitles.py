"""Build subtitle words from the script; Whisper is used only as a timing source."""
from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any

UNITS_0_29 = (
    "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece "
    "catorce quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno "
    "veintidos veintitres veinticuatro veinticinco veintiseis veintisiete "
    "veintiocho veintinueve"
).split()
TENS = {
    30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta",
    70: "setenta", 80: "ochenta", 90: "noventa",
}
HUNDREDS = {
    2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos",
    6: "seiscientos", 7: "setecientos", 8: "ochocientos", 9: "novecientos",
}

NUMBER_WORDS = set(
    UNITS_0_29 + list(TENS.values()) + list(HUNDREDS.values())
    + [
        "un", "una", "cien", "mil", "millon", "millones", "billon", "billones",
        "veintiun", "veintiuna",
    ]
)
NUMBER_WORDS.update(w[:-2] + "as" for w in HUNDREDS.values())

MEASURE_UNITS = set(
    """
    kilometro kilometros km km2 km3 metro metros m m2 m3 centimetro centimetros cm
    milimetro milimetros mm litro litros l mililitro mililitros ml
    gramo gramos g kilogramo kilogramos kg kilo kilos tonelada toneladas t
    segundo segundos seg minuto minutos hora horas h dia dias semana semanas
    mes meses ano anos decada decadas siglo siglos
    dolar dolares usd eur euro euros bolivar bolivares bs centavo centavos
    porcentaje porciento
    grado grados hectarea hectareas ha
    vatio vatios watt watts kw mw tonelada
    vez veces
    """.split()
)
UNIT_MODIFIERS = set("cubico cubicos cubica cubicas cuadrado cuadrados cuadrada cuadradas lineales".split())
UNIT_SYMBOLS = {"%", "km³", "km²", "m³", "m²", "m³/s", "km³/día", "$", "€"}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.replace("º", "")


def clean(text: str) -> str:
    return re.sub(r"[^a-z0-9%$€/²³]+", "", normalize(text)).strip("/")


def int_to_words(n: int, feminine: bool = False) -> list[str]:
    if n < 0:
        return ["menos"] + int_to_words(-n, feminine)
    if n < 30:
        return [UNITS_0_29[n]]
    if n < 100:
        ten, unit = (n // 10) * 10, n % 10
        return [TENS[ten]] + (["y", UNITS_0_29[unit]] if unit else [])
    if n == 100:
        return ["cien"]
    if n < 1000:
        h, rest = divmod(n, 100)
        head = "ciento" if h == 1 else HUNDREDS[h]
        return [head] + (int_to_words(rest) if rest else [])
    for scale, singular, plural in (
        (10**12, "billon", "billones"),
        (10**9, "mil millones", "mil millones"),
        (10**6, "millon", "millones"),
        (1000, "mil", "mil"),
    ):
        if n >= scale:
            if scale == 10**9:
                continue
            count, rest = divmod(n, scale)
            if scale == 1000 and count == 1:
                head = ["mil"]
            elif count == 1:
                head = ["un", singular]
            else:
                head = int_to_words(count) + plural.split()
                if head[-2] == "uno":
                    head[-2] = "un"
                elif head[-2] == "veintiuno":
                    head[-2] = "veintiun"
            return head + (int_to_words(rest) if rest else [])
    raise ValueError(n)


def canonical(word: str) -> str:
    """Align-only canonical forms for Spanish numeric variants."""
    aliases = {
        "un": "uno", "una": "uno", "veintiun": "veintiuno", "veintiuna": "veintiuno",
        "cien": "ciento",
    }
    word = aliases.get(word, word)
    if word.endswith("cientas") or word in {"doscientas", "quinientas", "setecientas", "novecientas"}:
        word = word[:-1] + "os"
    return word


def expand_number(token: str) -> list[str]:
    """Convert a numeric token in Spanish (85.000, 3,37, 2026) into spoken words."""
    t = normalize(token)
    m = re.search(r"\d+(?:[.,]\d+)*", t)
    if not m:
        return []
    num = m.group(0)
    parts = re.split(r"([.,])", num)
    whole = parts[0]
    decimals = ""
    i = 1
    while i < len(parts):
        sep, chunk = parts[i], parts[i + 1]
        rest_pairs = len(parts[i:]) // 2
        if decimals == "" and sep == "." and len(chunk) == 3:
            whole += chunk
        elif decimals == "" and sep == "," and len(chunk) == 3 and parts.count(",") > 1:
            whole += chunk
        else:
            decimals += chunk
        i += 2

    if len(whole) > 15 or (len(whole) > 1 and whole.startswith("0")):
        words = [UNITS_0_29[int(c)] for c in whole]
    else:
        words = int_to_words(int(whole))
    if decimals:
        words.append("coma")
        zeros = len(decimals) - len(decimals.lstrip("0"))
        words.extend(["cero"] * zeros)
        if zeros < len(decimals):
            tail = decimals[zeros:]
            if len(tail) <= 15:
                words.extend(int_to_words(int(tail)))
            else:
                words.extend(UNITS_0_29[int(c)] for c in tail)

    prefix = t[: m.start()]
    suffix = t[m.end():]
    out: list[str] = []
    if "$" in prefix:
        out.append("dolares")
    out.extend(words)
    suffix_map = {
        "%": ["por", "ciento"],
        "m3": [], "km3": [],
    }
    if "%" in suffix:
        out.extend(["por", "ciento"])
    else:
        cleaned_suffix = normalize(suffix).replace("²", "2").replace("³", "3")
        # normalize() decomposes superscripts into plain digits only for compatibility
        out.extend(re.findall(r"[a-z]+", cleaned_suffix))
    return out


def expand(token: str) -> list[str]:
    t = normalize(token)
    symbols = {
        "m³/s": "metros cubicos por segundo",
        "km³/dia": "kilometros cubicos por dia",
        "km³": "kilometros cubicos",
        "m³": "metros cubicos",
        "km²": "kilometros cuadrados",
        "m²": "metros cuadrados",
        "%": "por ciento",
    }
    stripped = t.strip("¿?¡!.,;:()\"'")
    if stripped in symbols:
        return symbols[stripped].split()
    # Separate a leading numeric value from an attached unit.
    m = re.match(r"^([^\d]*)(\d+(?:[.,]\d+)*)(.*)$", stripped)
    if m:
        prefix, number, suffix = m.groups()
        if suffix in symbols:
            return expand_number(prefix + number) + symbols[suffix].split()
        return [canonical(w) for w in expand_number(prefix + number + suffix)]
    return [canonical(w) for w in re.findall(r"[a-z0-9]+", t)]


def _merge_whisper_fragments(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Join split numeric fragments such as '85' + '.000' for alignment only."""
    merged: list[dict[str, Any]] = []
    for w in words:
        text = str(w["text"]).strip()
        if not text:
            continue
        if (
            merged
            and re.search(r"\d$", merged[-1]["text"])
            and re.match(r"^[.,]\d", text)
        ):
            merged[-1]["text"] += text
            merged[-1]["end"] = float(w["end"])
        else:
            merged.append({"text": text, "start": float(w["start"]), "end": float(w["end"])})
    return merged


def _alignment(a: list[str], b: list[str]) -> list[tuple[int | None, int | None]]:
    """Global Needleman-Wunsch alignment with fuzzy substitutions."""
    n, m = len(a), len(b)
    gap = 1.0
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bt: list[list[int]] = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = i * gap
        bt[i][0] = 1
    for j in range(1, m + 1):
        dp[0][j] = j * gap
        bt[0][j] = 2

    def sub_cost(x: str, y: str) -> float:
        if x == y:
            return 0.0
        ratio = difflib.SequenceMatcher(None, x, y).ratio()
        if ratio >= 0.8 and min(len(x), len(y)) >= 4:
            return 0.4
        return 1.6

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            diag = dp[i - 1][j - 1] + sub_cost(a[i - 1], b[j - 1])
            up = dp[i - 1][j] + gap
            left = dp[i][j - 1] + gap
            best = diag
            move = 0
            if up < best:
                best, move = up, 1
            if left < best:
                best, move = left, 2
            dp[i][j] = best
            bt[i][j] = move

    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        move = bt[i][j]
        if i > 0 and j > 0 and move == 0:
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif i > 0 and (j == 0 or move == 1):
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    pairs.reverse()
    return pairs


def _weight(text: str) -> float:
    return float(max(2, len(clean(text))))


def align_scene(
    narration: str,
    whisper_words: list[dict[str, Any]],
    scene_id: str,
    scene_start: float,
    scene_end: float,
) -> list[dict[str, Any]]:
    """Return one timed entry per script token. The returned text is verbatim script text."""
    script_tokens = narration.split()
    if not script_tokens:
        return []

    a: list[dict[str, Any]] = []
    for idx, token in enumerate(script_tokens):
        expanded = expand(token) or [clean(token)]
        for e in expanded:
            a.append({"text": e, "owner": idx})

    b: list[dict[str, Any]] = []
    for w in _merge_whisper_fragments(whisper_words):
        expanded = expand(w["text"])
        if not expanded:
            continue
        start = min(max(float(w["start"]), scene_start), scene_end)
        end = min(max(float(w["end"]), start), scene_end)
        total = sum(_weight(e) for e in expanded)
        cur = start
        for e in expanded:
            nxt = cur + (end - start) * _weight(e) / total
            b.append({"text": e, "start": cur, "end": nxt})
            cur = nxt

    # Anchor only exact or near-exact matches. Erroneous recognized spans are
    # interpolated between these anchors, while still using the recognized span.
    pairs = _alignment([x["text"] for x in a], [x["text"] for x in b])
    times: list[tuple[float, float] | None] = [None] * len(a)
    matched = [False] * len(a)
    for i, j in pairs:
        if i is not None and j is not None:
            x, y = a[i]["text"], b[j]["text"]
            if x == y or (
                min(len(x), len(y)) >= 4
                and difflib.SequenceMatcher(None, x, y).ratio() >= 0.8
            ):
                times[i] = (b[j]["start"], b[j]["end"])
                matched[i] = True

    # Fill unmatched runs. Use unmatched Whisper time inside the same gap when present.
    # Map each script position to the preceding/following aligned Whisper index is
    # easier by scanning the alignment path.
    path_index_of_a: dict[int, int] = {}
    for p, (i, _) in enumerate(pairs):
        if i is not None:
            path_index_of_a[i] = p

    i = 0
    while i < len(a):
        if times[i] is not None:
            i += 1
            continue
        start_i = i
        while i < len(a) and times[i] is None:
            i += 1
        end_i = i  # exclusive

        left_time = times[start_i - 1][1] if start_i > 0 else scene_start  # type: ignore[index]
        right_time = times[end_i][0] if end_i < len(a) else scene_end  # type: ignore[index]
        left_path = path_index_of_a[start_i - 1] if start_i > 0 else -1
        right_path = path_index_of_a[end_i] if end_i < len(a) else len(pairs)
        between_b = [
            j for (_, j) in pairs[left_path + 1 : right_path] if j is not None
        ]
        if between_b:
            left_time = b[between_b[0]]["start"]
            right_time = b[between_b[-1]]["end"]
        if start_i > 0:
            prev = times[start_i - 1]
            assert prev is not None
            left_time = max(left_time, prev[0])
        right_time = max(left_time, right_time)

        total = sum(_weight(a[k]["text"]) for k in range(start_i, end_i))
        cur = left_time
        for k in range(start_i, end_i):
            nxt = cur + (right_time - left_time) * _weight(a[k]["text"]) / total
            times[k] = (cur, nxt)
            cur = nxt

    # If Whisper merged or misheard part of a numeric phrase, partial matches
    # (for example the "tres" inside "283") can distort neighboring timings.
    # Redistribute the whole interval between reliable non-numeric anchors.
    a_to_path = {i: p for p, (i, _) in enumerate(pairs) if i is not None}
    anchors = [
        i for i in range(len(a))
        if matched[i]
        and a[i]["text"] not in {canonical(w) for w in NUMBER_WORDS}
        and a[i]["text"] not in {"y", "coma"}
    ]
    boundaries = [-1] + anchors + [len(a)]
    for left, right in zip(boundaries, boundaries[1:]):
        lo, hi = left + 1, right
        if lo >= hi or all(matched[lo:hi]):
            continue
        p_left = a_to_path[left] if left >= 0 else -1
        p_right = a_to_path[right] if right < len(a) else len(pairs)
        heard = [j for _, j in pairs[p_left + 1:p_right] if j is not None]
        if heard:
            begin = b[heard[0]]["start"]
            finish = b[heard[-1]]["end"]
        else:
            begin = times[left][1] if left >= 0 else scene_start  # type: ignore[index]
            finish = times[right][0] if right < len(a) else scene_end  # type: ignore[index]
        finish = max(begin, finish)
        total = sum(_weight(a[k]["text"]) for k in range(lo, hi))
        cur = begin
        for k in range(lo, hi):
            nxt = cur + (finish - begin) * _weight(a[k]["text"]) / total
            times[k] = (cur, nxt)
            cur = nxt

    out: list[dict[str, Any]] = []
    prev_start = scene_start
    for idx, token in enumerate(script_tokens):
        owned = [k for k, x in enumerate(a) if x["owner"] == idx]
        first = times[owned[0]]
        last = times[owned[-1]]
        assert first is not None and last is not None
        start = max(prev_start, first[0], scene_start)
        end = max(start, last[1])
        end = min(end, scene_end)
        start = min(start, end)
        out.append(
            {
                "text": token,
                "start": round(start, 3),
                "end": round(end, 3),
                "scene_id": scene_id,
                "source": "script",
            }
        )
        prev_start = start

    # Ensure each token ends no later than the following token starts.
    for k in range(len(out) - 1):
        if out[k]["end"] > out[k + 1]["start"]:
            out[k]["end"] = out[k + 1]["start"]

    _assign_atomic_groups(out)
    return out


def _ends_phrase(token: str) -> bool:
    return bool(re.search(r"[.,;:!?…][\"')»]*$", token))


def _is_number(token: str) -> bool:
    c = clean(token)
    if c in NUMBER_WORDS:
        return True
    raw = token.strip("¿?¡!.,;:()\"'")
    return bool(re.match(r"^[$€]?\d", raw))


def _is_unit(token: str) -> bool:
    raw = token.strip("¿?¡!.,;:()\"'")
    c = clean(token)
    return c in MEASURE_UNITS or raw in UNIT_SYMBOLS or normalize(raw) in UNIT_SYMBOLS


def _assign_atomic_groups(words: list[dict[str, Any]]) -> None:
    """Mark each number, plus its following unit, as one indivisible subtitle unit."""
    n = len(words)
    i = 0
    gid = 0
    while i < n:
        start = i
        end = i
        numeric = False
        if _is_number(words[i]["text"]):
            numeric = True
            # Currency prefix: "$" / "USD" before the amount.
            while end + 1 < n and not _ends_phrase(words[end]["text"]):
                nxt = words[end + 1]["text"]
                c = clean(nxt)
                if _is_number(nxt):
                    end += 1
                    continue
                if c in {"y", "coma"} and end + 2 < n and _is_number(words[end + 2]["text"]):
                    end += 2
                    continue
                break

            # Do not treat lone articles "un"/"una" as quantities unless a unit follows.
            only_article = end == start and clean(words[start]["text"]) in {"un", "una"}
            unit_pos = end + 1
            if (
                unit_pos + 1 < n
                and not _ends_phrase(words[end]["text"])
                and clean(words[unit_pos]["text"]) == "de"
                and clean(words[end]["text"]) in {"millones", "billones", "millon", "billon"}
            ):
                unit_pos += 1

            has_unit = False
            if not _ends_phrase(words[end]["text"]) and unit_pos < n:
                tok = words[unit_pos]["text"]
                c = clean(tok)
                if _is_unit(tok):
                    end = unit_pos
                    has_unit = True
                elif (
                    c == "por"
                    and unit_pos + 1 < n
                    and clean(words[unit_pos + 1]["text"]) == "ciento"
                ):
                    end = unit_pos + 1
                    has_unit = True
            if has_unit:
                while end + 1 < n and not _ends_phrase(words[end]["text"]):
                    nxt = clean(words[end + 1]["text"])
                    if nxt in UNIT_MODIFIERS:
                        end += 1
                        continue
                    if (
                        nxt in {"por", "al", "a"}
                        and end + 2 < n
                        and _is_unit(words[end + 2]["text"])
                    ):
                        end += 2
                        continue
                    break
            if only_article and not has_unit:
                numeric = False
        elif clean(words[i]["text"]) in {"$", "€", "usd", "bs"} and i + 1 < n and _is_number(words[i + 1]["text"]):
            # Include a separate currency symbol in the following numeric group later.
            pass

        if numeric:
            if (
                start > 0
                and words[start - 1]["text"] in {"$", "€", "USD", "Bs."}
                and words[start - 1].get("atomic", False) is False
            ):
                prev_gid = words[start - 1]["group"]
                for k in range(start, end + 1):
                    words[k]["group"] = prev_gid
                    words[k]["atomic"] = True
                words[start - 1]["atomic"] = True
            else:
                for k in range(start, end + 1):
                    words[k]["group"] = gid
                    words[k]["atomic"] = end > start
                gid += 1
        else:
            end = start
            words[i]["group"] = gid
            words[i]["atomic"] = False
            gid += 1
        i = end + 1


def align_script_subtitles(
    script: dict[str, Any], timings: dict[str, Any], numeric_digits: bool = True
) -> list[dict[str, Any]]:
    """Align every scene independently and return script-derived subtitle words."""
    scenes = {s["id"]: s for s in script["scenes"]}
    result: list[dict[str, Any]] = []
    for ts in timings["scenes"]:
        scene = scenes[ts["id"]]
        heard = ts.get("whisper_words", ts.get("words", []))
        aligned = align_scene(
            scene["narration"],
            heard,
            scene["id"],
            float(ts["start_sec"]),
            float(ts["end_sec"]),
        )
        expected = scene["narration"].split()
        if [w["text"] for w in aligned] != expected:
            raise ValueError(f"Subtitle text differs from script in scene {scene['id']}")
        result.extend(format_script_numbers(aligned) if numeric_digits else aligned)
    return result



def _parse_spanish_cardinal(tokens: list[str]) -> int:
    values: dict[str, int] = {w: i for i, w in enumerate(UNITS_0_29)}
    values.update({w: n for n, w in TENS.items()})
    values.update({w: n * 100 for n, w in HUNDREDS.items()})
    values.update({"cien": 100, "ciento": 100})
    ws = [canonical(clean(t)) for t in tokens if clean(t) != "y"]

    scales = [
        ({"billon", "billones"}, 10**12),
        ({"millon", "millones"}, 10**6),
        ({"mil"}, 1000),
    ]

    def parse(seq: list[str], level: int) -> int:
        if not seq:
            return 0
        if level >= len(scales):
            result = 0
            for w in seq:
                if w not in values:
                    raise ValueError(f"Unknown Spanish number word: {w}")
                result += values[w]
            return result
        names, scale = scales[level]
        for i, w in enumerate(seq):
            if w in names:
                left = parse(seq[:i], level + 1) if i else 1
                return left * scale + parse(seq[i + 1:], level + 1)
        return parse(seq, level + 1)

    return parse(ws, 0)


def _format_int(n: int, year: bool = False) -> str:
    if year:
        return str(n)
    return f"{n:,}".replace(",", ".")


def format_script_numbers(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Render written script numbers as digits for readability.

    Conversion depends only on the script. Existing digit expressions, articles
    and all non-numeric words are preserved.
    """
    result: list[dict[str, Any]] = []
    i = 0
    while i < len(words):
        w = words[i]
        c = clean(w["text"])
        if c not in NUMBER_WORDS:
            result.append(dict(w))
            i += 1
            continue

        j = i
        while j + 1 < len(words) and not _ends_phrase(words[j]["text"]):
            nxt = words[j + 1]
            if nxt.get("group") != w.get("group") or nxt.get("scene_id") != w.get("scene_id"):
                break
            nc = clean(nxt["text"])
            if nc in NUMBER_WORDS:
                j += 1
                continue
            if nc in {"y", "coma"} and j + 2 < len(words):
                following = words[j + 2]
                if (
                    following.get("group") == w.get("group")
                    and clean(following["text"]) in NUMBER_WORDS
                ):
                    j += 1
                    continue
            break

        span = words[i:j + 1]
        texts = [x["text"] for x in span]
        if len(span) == 1 and c in {"un", "una", "uno"}:
            result.append(dict(w))
            i = j + 1
            continue

        normalized = [clean(t) for t in texts]
        if "coma" in normalized:
            k = normalized.index("coma")
            whole = _parse_spanish_cardinal(texts[:k])
            decimal_tokens = texts[k + 1:]
            zeros = 0
            while zeros < len(decimal_tokens) - 1 and clean(decimal_tokens[zeros]) == "cero":
                zeros += 1
            decimal = "0" * zeros + str(_parse_spanish_cardinal(decimal_tokens[zeros:]))
        else:
            whole = _parse_spanish_cardinal(texts)
            decimal = ""

        year = (
            i > 0
            and clean(words[i - 1]["text"]) in {"ano", "anos", "a"}
            and 1000 <= whole <= 2999
        )
        number = _format_int(whole, year=year)
        if decimal:
            number += "," + decimal
        # Keep very large round amounts readable: 280.000 millones.
        if (
            not decimal
            and whole >= 10**9
            and whole % 10**6 == 0
            and normalized[-1] in {"millon", "millones"}
        ):
            suffix_word = "millón" if whole == 10**6 else "millones"
            number = _format_int(whole // 10**6) + " " + suffix_word
        prefix = re.match(r"^[¿¡(\"«]*", texts[0]).group(0)  # type: ignore[union-attr]
        suffix = re.search(r"[.,;:!?…\"»)]*$", texts[-1]).group(0)  # type: ignore[union-attr]
        merged = dict(w)
        merged.update(
            {
                "text": prefix + number + suffix,
                "start": span[0]["start"],
                "end": span[-1]["end"],
                "spoken_text": " ".join(texts),
            }
        )
        result.append(merged)
        i = j + 1
    return result
