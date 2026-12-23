"""Checks that an observed marketplace listing is the product its search target describes.

The verdict has three states. ``match`` means nothing in the seller's title contradicts the
target and the title positively identifies it. ``uncertain`` means the title cannot confirm the
target (missing title, different bundle size, no identifying token), so a person must check the
listing. ``mismatch`` means the title describes something else: an accessory, software instead of
hardware, another platform, another variant or another model code.
"""

import re
import unicodedata
from typing import Any, Dict, List, Optional

from .edition_matcher import edition_doubt

MATCH = "match"
UNCERTAIN = "uncertain"
MISMATCH = "mismatch"

ONLY_MARKER = re.compile(r"のみ|だけ|only", re.IGNORECASE)
HARDWARE_MARKER = re.compile(r"本体|付き|付属|付|セット品|一式|完品|with\s", re.IGNORECASE)

FOOTWEAR_AND_CLOTHING = re.compile(
    r"asics|suku2|スクスク|スニーカー|シューズ|靴|スリッポン|サンダル|ブーツ|tシャツ|パーカー", re.IGNORECASE
)

ACCESSORY_TERMS = [
    (re.compile(r"シリコンカバー|シリコンケース|ハードカバー|保護カバー|カバー|スキンシール|ステッカー"), "pokrowiec / naklejka zamiast sprzętu"),
    (re.compile(r"保護フィルム|液晶フィルム|ガラスフィルム|保護シート"), "folia ochronna zamiast sprzętu"),
    (re.compile(r"交換用シェル|交換用外装|ハウジング|シェル|外装|フロントパネル|バックパネル"), "obudowa / części zamiast sprzętu"),
    (re.compile(r"レンズフード|フード|キャップ|フィルター"), "osłona / dekiel / filtr zamiast obiektywu"),
    (re.compile(r"互換バッテリー|バッテリーパック|充電器|acアダプタ|アダプター|ケーブル|充電スタンド", re.IGNORECASE), "ładowarka / bateria / kabel zamiast sprzętu"),
    (re.compile(r"joy-?con|ジョイコン|ドック|dock|ストラップ|タッチペン", re.IGNORECASE), "akcesorium zamiast konsoli"),
]

PACKAGING_TERMS = re.compile(r"外箱|空箱|元箱|化粧箱|箱|取扱説明書|説明書|取説|マニュアル")
CASE_TERMS = re.compile(r"カメラケース|ケース|ポーチ")

SOFTWARE_TERMS = re.compile(
    r"ソフト|カセット|ロムカセット|umd|ディスクのみ|ゲームディスク|本セット|本まとめ|まとめ売り|スタンダードエディション|特別版",
    re.IGNORECASE,
)
CONTROLLER_TERMS = re.compile(r"コントローラー|コントローラ|dualsense|dualshock|デュアルセンス|デュアルショック|パッド|\bpad\b", re.IGNORECASE)
LOT_TERMS = re.compile(r"ソフト|まとめ|本セット|\d+\s*本|\d+\s*点|大量|セット", re.IGNORECASE)

PLATFORM_PATTERNS = {
    "switch": re.compile(r"switch|スイッチ|hdh-001|hac-001|heg-001", re.IGNORECASE),
    "3ds": re.compile(r"3ds|2ds|ctr-001|spr-001|ktr-001|red-001|jan-001", re.IGNORECASE),
    "ds": re.compile(r"(?<![0-9a-z])dsi?(?![a-z])|ds\s*lite|dsライト|usg-001|ntr-001|twl-001|utl-001", re.IGNORECASE),
    "gba": re.compile(r"ゲームボーイアドバンス|ゲームボーイミクロ|game\s*boy\s*(advance|micro)|gba|ags-\d{3}|agb-001|oxy-001", re.IGNORECASE),
    "gbc": re.compile(r"ゲームボーイカラー|game\s*boy\s*colou?r|gbc|cgb-001", re.IGNORECASE),
    "vita": re.compile(r"vita|ヴィータ|ビータ|pch-[12]\d{3}", re.IGNORECASE),
    "psp": re.compile(r"psp|プレイステーションポータブル", re.IGNORECASE),
    "ps5": re.compile(r"ps5|playstation\s*5|プレイステーション5|dualsense|デュアルセンス", re.IGNORECASE),
    "ps4": re.compile(r"ps4|playstation\s*4|プレイステーション4|dualshock\s*4|cuh-", re.IGNORECASE),
    "ps2": re.compile(r"ps2|playstation\s*2|プレイステーション2|dualshock\s*2|scph-[13579]\d{4}", re.IGNORECASE),
    "ps1": re.compile(r"ps1|psone|ps\s*one|初代プレイステーション|scph-\d{3,4}(?!\d)", re.IGNORECASE),
    "gamecube": re.compile(r"gamecube|ゲームキューブ|dol-\d{3}", re.IGNORECASE),
}

CONSOLE_CATEGORIES = {
    "nintendo_switch_lite",
    "nintendo_switch",
    "nintendo_3ds_handhelds",
    "nintendo_ds_handhelds",
    "gameboy_advance_retro",
    "ps_vita",
    "psp_handheld",
    "ps1_consoles",
    "retro_consoles_no_battery",
    "high_margin_curated_consoles",
}
CONTROLLER_CATEGORIES = {"ps5_limited_controllers", "ps_retro_limited_controllers"}
LOT_CATEGORIES = {"retro_games_mix", "danshari_mystery_lots"}
CAMERA_CATEGORIES = {"film_cameras_point_shoot"}
LENS_CATEGORIES = {"analog_lenses"}

BRAND_TOKENS = {
    "canon", "nikon", "pentax", "olympus", "minolta", "konica", "fuji", "fujifilm", "ricoh",
    "yashica", "kyocera", "sony", "nintendo", "asahi", "contax", "mamiya", "playstation", "hori",
}
GENERIC_TOKENS = {
    "the", "and", "edition", "limited", "version", "wersja", "new", "box", "boxed", "cib", "komplet",
    "with", "for", "black", "white", "czarny", "czarna", "biały", "biała", "red", "blue", "green",
    "silver", "prime", "date", "zoom", "lens", "camera", "aparat", "obiektyw", "kontroler",
    "controller", "wireless", "standard", "dual", "mini", "auto", "compact", "dedykowane", "etui",
    "oryginalny", "naciąg", "ręczny", "weatherproof", "mount", "kolekcja", "zestaw",
}

ZOOM_PATTERN = re.compile(r"zoom|ズーム|panorama|パノラマ", re.IGNORECASE)
MOTORISED_PC35AF = re.compile(r"pc-?35af-?m", re.IGNORECASE)
MEASUREMENT_TOKEN = re.compile(r"^(f?\d+(\.\d+)?(mm)?|\d+-\d+mm|f/?\d+(\.\d+)?)$")
MODEL_CODE = re.compile(r"(?<![a-z])([a-z]{2,5})-?(\d{1,4}[a-z]?)(?![a-z0-9])")
CODE_SEPARATOR = r"[\s\-‐-―ー−_・/(\[]{0,3}(?:本体)?[\s\-‐-―ー−_・/(\[]{0,3}"
NOT_A_PRICE_OR_COUNT = r"(?!\d|\s*(?:円|yen|jpy|本(?!体)|点|台|枚|個|gb|mb))"
CONSOLE_CODES = {
    "psp": re.compile(rf"(?:psp|プレイステーションポータブル){CODE_SEPARATOR}([123]000){NOT_A_PRICE_OR_COUNT}"),
    "pch": re.compile(rf"(?:pch|vita|ヴィータ|ビータ){CODE_SEPARATOR}(1000|1100|2000){NOT_A_PRICE_OR_COUNT}"),
    "scph": re.compile(rf"(?<![a-z])scph{CODE_SEPARATOR}(\d{{3,4}}){NOT_A_PRICE_OR_COUNT}"),
    **{
        prefix: re.compile(rf"(?<![a-z]){prefix}{CODE_SEPARATOR}([01]01){NOT_A_PRICE_OR_COUNT}")
        for prefix in (
            "ags", "agb", "cgb", "oxy", "ntr", "usg", "twl", "utl", "ctr", "spr", "ktr", "red", "jan",
            "hac", "hdh", "heg", "dol",
        )
    },
}
LISTED_CONSOLE_CODE = re.compile(rf"\s*[/&,、・と]\s*([123]000){NOT_A_PRICE_OR_COUNT}")
CODES_THAT_SEPARATE_MODELS = {"psp", "pch", "ags"}
COLOUR_WORD = (
    r"(?:ブルー|グレー|グレイ|ピンク|グリーン|イエロー|パープル|ブラウン|オレンジ|レッド|ベージュ|シルバー|ゴールド|ブラック"
    r"|ターコイズ|コーラル|ラベンダー|ローズ)"
)
LITE_MODEL = re.compile(rf"lite|ライト(?!{COLOUR_WORD})|(?:switch|スイッチ|(?<!3)ds)ライト")
LITE_OR_COLOUR = re.compile(rf"(?:switch|スイッチ|(?<!3)ds)\s+ライト(?={COLOUR_WORD})")
LITE_UNCLEAR = "Tytuł nie rozstrzyga, czy ライト to model Lite, czy jasny kolor"
QUANTITY_IN_TARGET = re.compile(r"(\d{1,3})\s*(?:szt|gier|kartridży|kartridzy|konsol|kartonów|umd|items)", re.IGNORECASE)
QUANTITY_IN_TITLE = re.compile(r"(\d{1,3})\s*(?:本|点|台|枚)")


class ProductMatchResult:
    """Outcome of comparing one listing title with one search target."""

    def __init__(self, status: str, reasons: Optional[List[str]] = None):
        self.status = status
        self.reasons = reasons or []

    @property
    def is_match(self) -> bool:
        return self.status == MATCH

    @property
    def reason(self) -> str:
        return "; ".join(self.reasons)

    def to_dict(self) -> Dict[str, Any]:
        return {"status": self.status, "reasons": list(self.reasons)}


def normalise(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").lower()


def detect_platforms(text: str) -> set:
    return {name for name, pattern in PLATFORM_PATTERNS.items() if pattern.search(text)}


def target_platform(category_id: str, model: str) -> Optional[str]:
    category_platforms = {
        "nintendo_switch_lite": "switch",
        "nintendo_switch": "switch",
        "nintendo_3ds_handhelds": "3ds",
        "nintendo_ds_handhelds": "ds",
        "ps_vita": "vita",
        "psp_handheld": "psp",
        "ps5_limited_controllers": "ps5",
    }
    if category_id in category_platforms:
        return category_platforms[category_id]
    text = normalise(model)
    if "game boy color" in text or "gbc" in text:
        return "gbc"
    found = detect_platforms(text)
    for candidate in ("3ds", "gba", "gbc", "vita", "psp", "ps5", "ps4", "ps2", "ps1", "gamecube", "switch", "ds"):
        if candidate in found:
            return candidate
    return None


def target_kind(category_id: str, model: str) -> str:
    text = normalise(model)
    if category_id in LOT_CATEGORIES or any(word in text for word in ("zestaw", "pakiet", "karton", "lot ")):
        return "lot"
    if category_id in CONTROLLER_CATEGORIES or any(word in text for word in ("dualshock", "dualsense", "kontroler", "controller")):
        return "controller"
    if category_id in CAMERA_CATEGORIES:
        return "camera"
    if category_id in LENS_CATEGORIES:
        return "lens"
    if category_id in CONSOLE_CATEGORIES:
        return "console"
    return "other"


def distinctive_tokens(model: str) -> List[str]:
    tokens = re.split(r"[\s/()\[\]\-+,:;&]+", normalise(model))
    return [
        token for token in tokens
        if len(token) >= 2
        and token not in BRAND_TOKENS
        and token not in GENERIC_TOKENS
        and not MEASUREMENT_TOKEN.match(token)
        and re.search(r"[a-z]", token)
    ]


def model_codes(text: str) -> Dict[str, set]:
    normalised = normalise(text)
    codes: Dict[str, set] = {}
    for prefix, pattern in CONSOLE_CODES.items():
        for found in pattern.finditer(normalised):
            codes.setdefault(prefix, set()).add(found.group(1))
            listed = LISTED_CONSOLE_CODE.match(normalised, found.end())
            while listed and prefix in {"psp", "pch"}:
                codes[prefix].add(listed.group(1))
                listed = LISTED_CONSOLE_CODE.match(normalised, listed.end())
    for prefix, number in MODEL_CODE.findall(normalised):
        if prefix in {"mm", "f", "ver", "no", "vol", "date"} or prefix in CONSOLE_CODES:
            continue
        codes.setdefault(prefix, set()).add(number)
    return codes


def check_accessory_only(title: str, kind: str) -> Optional[ProductMatchResult]:
    if FOOTWEAR_AND_CLOTHING.search(title):
        return ProductMatchResult(MISMATCH, ["Obuwie / odzież – inna kategoria produktu"])
    has_hardware = bool(HARDWARE_MARKER.search(title))
    is_only = bool(ONLY_MARKER.search(title))
    for pattern, description in ACCESSORY_TERMS:
        if pattern.search(title) and (is_only or not has_hardware):
            if kind == "lens" and "フィルター" in title and has_hardware:
                continue
            return ProductMatchResult(MISMATCH, [f"Oferta to {description}"])
    if kind in {"console", "camera", "lens", "controller"} and PACKAGING_TERMS.search(title):
        if is_only or not has_hardware:
            return ProductMatchResult(MISMATCH, ["Oferta to samo pudełko / instrukcja bez sprzętu"])
    if kind in {"camera", "lens", "console"} and CASE_TERMS.search(title) and not has_hardware:
        if is_only:
            return ProductMatchResult(MISMATCH, ["Oferta to samo etui"])
        return ProductMatchResult(UNCERTAIN, ["Tytuł wskazuje etui – sprawdź, czy sprzęt jest w ofercie"])
    return None


def check_kind(title: str, kind: str) -> Optional[ProductMatchResult]:
    has_hardware = bool(re.search(r"本体", title))
    if kind == "console":
        if SOFTWARE_TERMS.search(title) and not has_hardware:
            return ProductMatchResult(MISMATCH, ["Oferta to gry / oprogramowanie, nie konsola"])
        if CONTROLLER_TERMS.search(title) and not has_hardware:
            return ProductMatchResult(MISMATCH, ["Oferta to kontroler, nie konsola"])
    if kind == "controller" and not CONTROLLER_TERMS.search(title):
        return ProductMatchResult(MISMATCH, ["Tytuł nie opisuje kontrolera"])
    if kind == "lot":
        if has_hardware and not re.search(r"ソフト|まとめ", title):
            return ProductMatchResult(MISMATCH, ["Oferta to sprzęt, nie pakiet gier"])
        if not LOT_TERMS.search(title):
            return ProductMatchResult(UNCERTAIN, ["Tytuł nie potwierdza pakietu wielu gier"])
    return None


def check_platform(title: str, target_model: str, category_id: str, kind: str) -> Optional[ProductMatchResult]:
    if kind not in {"console", "controller", "lot"}:
        return None
    if kind == "lot" and len(detect_platforms(normalise(target_model))) > 1:
        return None
    expected = target_platform(category_id, target_model)
    if not expected:
        return None
    found = detect_platforms(title)
    if expected == "gba" and "gbc" in found and "gba" not in found:
        return ProductMatchResult(MISMATCH, ["Game Boy Color zamiast Game Boy Advance"])
    if expected == "gbc" and "gba" in found:
        return ProductMatchResult(MISMATCH, ["Game Boy Advance zamiast Game Boy Color"])
    if expected == "ds" and "3ds" in found and not re.search(r"(?<![0-9a-z])dsi?(?![a-z])|ds\s*lite", re.sub(r"3ds", "", title)):
        return ProductMatchResult(MISMATCH, ["Nintendo 3DS zamiast Nintendo DS"])
    if expected not in found:
        others = found - {expected}
        if expected == "gbc" and re.search(r"ゲームボーイ|game\s*boy", title, re.IGNORECASE) and not others:
            return None
        if others:
            return ProductMatchResult(MISMATCH, [f"Tytuł dotyczy innej platformy ({', '.join(sorted(others))})"])
        return ProductMatchResult(UNCERTAIN, ["Tytuł nie potwierdza platformy"])
    return None


def check_variant(title: str, target_model: str, category_id: str) -> Optional[ProductMatchResult]:
    target = normalise(target_model)
    if category_id == "nintendo_switch_lite" or "switch lite" in target:
        if not LITE_MODEL.search(title) and "hdh-001" not in title:
            if LITE_OR_COLOUR.search(title):
                return ProductMatchResult(UNCERTAIN, [LITE_UNCLEAR])
            return ProductMatchResult(MISMATCH, ["Switch zamiast Switch Lite"])
    elif category_id == "nintendo_switch" or "switch" in target:
        if LITE_MODEL.search(title) or "hdh-001" in title:
            return ProductMatchResult(MISMATCH, ["Switch Lite zamiast Switch"])
        if LITE_OR_COLOUR.search(title):
            return ProductMatchResult(UNCERTAIN, [LITE_UNCLEAR])
    if re.search(r"switch\s*2|スイッチ\s*2", title) and not re.search(r"switch\s*2", target):
        return ProductMatchResult(MISMATCH, ["Switch 2 zamiast wskazanego modelu"])
    if ("有機el" in title or "oled" in title) and "switch" in target and "oled" not in target:
        return ProductMatchResult(UNCERTAIN, ["Wersja OLED – inna wycena niż cel"])

    if "3ds" in target or category_id == "nintendo_3ds_handhelds":
        target_new = "new" in target
        title_new = "new" in title or "ニュー" in title
        if title_new and not target_new:
            return ProductMatchResult(MISMATCH, ["New 3DS zamiast starego 3DS"])
        if target_new and not title_new:
            return ProductMatchResult(UNCERTAIN, ["Tytuł nie potwierdza wersji New 3DS"])

    target_large = bool(re.search(r"\b(ll|xl)\b", target))
    title_large = bool(re.search(r"(?<![a-z])(ll|xl)(?![a-z])", title))
    if target_platform(category_id, target_model) in {"3ds", "ds"}:
        if title_large and not target_large:
            return ProductMatchResult(MISMATCH, ["Wersja LL/XL zamiast standardowej"])
        if target_large and not title_large:
            return ProductMatchResult(UNCERTAIN, ["Tytuł nie potwierdza wersji LL/XL"])

    if target_platform(category_id, target_model) == "ds":
        target_lite = "lite" in target
        target_dsi = bool(re.search(r"dsi", target))
        title_lite = bool(LITE_MODEL.search(title)) or "usg-001" in title
        title_dsi = bool(re.search(r"dsi", title))
        if target_lite and title_dsi:
            return ProductMatchResult(MISMATCH, ["DSi zamiast DS Lite"])
        if target_dsi and title_lite:
            return ProductMatchResult(MISMATCH, ["DS Lite zamiast DSi"])

    if re.search(r"game boy advance sp|gba sp", target):
        if not re.search(r"sp|ags-", title):
            return ProductMatchResult(UNCERTAIN, ["Tytuł nie potwierdza wersji SP"])
    elif re.search(r"game boy advance|agb-001", target) and "micro" not in target:
        if re.search(r"(?<![a-z])sp(?![a-z])|ags-", title):
            return ProductMatchResult(MISMATCH, ["GBA SP zamiast klasycznego GBA"])
    if "micro" in target and not re.search(r"micro|ミクロ|oxy-001", title):
        return ProductMatchResult(UNCERTAIN, ["Tytuł nie potwierdza Game Boy Micro"])

    if "mju" in target or "μ" in target:
        if ("prime" in target or "35mm" in target or "ii" in target) and ZOOM_PATTERN.search(title):
            return ProductMatchResult(MISMATCH, ["Wariant zoom zamiast stałoogniskowego mju-II"])
    if "pc35af" in target and "pc35af-m" not in target and MOTORISED_PC35AF.search(title):
        return ProductMatchResult(MISMATCH, ["PC35AF-M zamiast manualnego PC35AF"])
    return None


def check_model_code(title: str, target_model: str, kind: str) -> Optional[ProductMatchResult]:
    target_codes = model_codes(target_model)
    title_codes = model_codes(title)
    for prefix, numbers in target_codes.items():
        observed = title_codes.get(prefix)
        if observed and not (observed & numbers):
            return ProductMatchResult(
                MISMATCH,
                [f"Inny kod modelu ({prefix.upper()}-{'/'.join(sorted(observed))} zamiast {prefix.upper()}-{'/'.join(sorted(numbers))})"],
            )
        if kind == "console" and prefix in CODES_THAT_SEPARATE_MODELS and not observed:
            return ProductMatchResult(
                UNCERTAIN,
                [f"Tytuł nie podaje kodu modelu {prefix.upper()}-{'/'.join(sorted(numbers))}"],
            )
    return None


def check_quantity(title: str, target_model: str, kind: str) -> Optional[ProductMatchResult]:
    target_match = QUANTITY_IN_TARGET.search(target_model or "")
    title_match = QUANTITY_IN_TITLE.search(title)
    if kind == "lot" and target_match and not title_match:
        return ProductMatchResult(UNCERTAIN, ["Tytuł nie podaje liczby sztuk w pakiecie"])
    if target_match and title_match:
        expected = int(target_match.group(1))
        observed = int(title_match.group(1))
        if observed != expected:
            return ProductMatchResult(UNCERTAIN, [f"Inna liczba sztuk ({observed} zamiast {expected}) – wycena celu nie pasuje"])
    return None


def check_identifying_token(title: str, target_model: str, kind: str) -> Optional[ProductMatchResult]:
    if kind not in {"camera", "lens", "controller", "other"}:
        return None
    tokens = distinctive_tokens(target_model)
    if not tokens:
        return None
    compact_title = re.sub(r"[\s\-_.]", "", title)
    if any(token in title or token.replace("-", "") in compact_title for token in tokens):
        return None
    return ProductMatchResult(UNCERTAIN, ["Tytuł nie zawiera nazwy modelu celu"])


def check_edition(title: str, target_model: str, kind: str) -> Optional[ProductMatchResult]:
    if kind not in {"console", "controller"}:
        return None
    doubt = edition_doubt(title, normalise(target_model), kind)
    return ProductMatchResult(UNCERTAIN, [doubt]) if doubt else None


class ProductMatcher:
    """Compares a listing's seller title with the search target it was attached to."""

    @classmethod
    def verify_deal(cls, target: Dict[str, Any], listing: Dict[str, Any]) -> ProductMatchResult:
        seller_title = (listing.get("seller_title") or "").strip()
        if not seller_title:
            return ProductMatchResult(UNCERTAIN, ["Brak tytułu sprzedawcy – tożsamości nie da się sprawdzić"])

        target_model = target.get("model") or ""
        category_id = target.get("category_id") or listing.get("category_id") or ""
        title = normalise(seller_title)
        kind = target_kind(category_id, target_model)

        checks = (
            lambda: check_accessory_only(title, kind),
            lambda: check_kind(title, kind),
            lambda: check_platform(title, target_model, category_id, kind),
            lambda: check_variant(title, target_model, category_id),
            lambda: check_model_code(title, target_model, kind),
            lambda: check_quantity(title, target_model, kind),
            lambda: check_identifying_token(title, target_model, kind),
            lambda: check_edition(title, target_model, kind),
        )
        uncertain_reasons: List[str] = []
        for check in checks:
            result = check()
            if result is None:
                continue
            if result.status == MISMATCH:
                return result
            uncertain_reasons.extend(result.reasons)
        if uncertain_reasons:
            return ProductMatchResult(UNCERTAIN, uncertain_reasons)
        return ProductMatchResult(MATCH, ["Tytuł sprzedawcy zgodny z celem"])
