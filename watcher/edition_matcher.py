import re
from typing import List, NamedTuple, Optional, Pattern


class Edition(NamedTuple):
    name: str
    target: Pattern
    title: List[Pattern]
    named_after_game: bool = False


def edition(name: str, target: str, *title: str, named_after_game: bool = False) -> Edition:
    return Edition(name, re.compile(target), [re.compile(pattern) for pattern in title], named_after_game)


FINAL_FANTASY = r"(?:ファイナル\W?ファンタジー|final\s*fantasy|(?<![a-z])ff)\s*"
MONSTER_HUNTER = r"(?:モンスター\W?ハンター|モンハン|monster\s*hunter|(?<![a-z])mh)\s*"

EDITIONS = [
    edition("Final Fantasy III Crystal", r"final fantasy iii", rf"{FINAL_FANTASY}(?:iii|3)(?![ivx\d])", named_after_game=True),
    edition("Final Fantasy XVI", r"final fantasy xvi", rf"{FINAL_FANTASY}(?:xvi|16)(?![ivx\d])"),
    edition("Rathalos", r"rathalos", r"リオレウス|rathalos"),
    edition("Metal Gear Solid V", r"metal gear solid v", r"メタル\W?ギア|metal\s*gear|mgs\s*[v5]", named_after_game=True),
    edition("Monster Hunter 4G", r"monster hunter 4g", rf"{MONSTER_HUNTER}4\s*g", named_after_game=True),
    edition("Hunters Model", r"hunters model", r"ハンターズ\W?モデル|hunter'?s\s*model"),
    edition("Monster Hunter Wilds", r"monster hunter wilds", r"ワイルズ|wilds"),
    edition("Dialga & Palkia", r"dialga|palkia", r"ディアルガ|パルキア|dialga|palkia"),
    edition("Torchic", r"torchic", r"アチャモ|torchic"),
    edition("Pokémon Center 3rd Anniversary", r"pokémon center 3rd", r"ポケモン\W?センター|pok[eé]mon\s*center",
            r"(?<!\d)3\s*周年|3rd|三周年"),
    edition("Super Famicom", r"super famicom", r"スーパー\W?ファミコン|スーファミ|super\s*famicom"),
    edition("Famicom 20th Anniversary", r"famicom", r"(?<!スーパー)ファミコン\W?(?:カラー|バージョン|エディション|モデル|仕様)|20\s*周年|20th"),
    edition("Tribal", r"tribal", r"トライバル|tribal"),
    edition("Astro Bot", r"astro bot", r"astro\s*bot|アストロ\W?ボット"),
    edition("God of War Ragnarök", r"god of war", r"ラグナロク|ragnar[oö]k"),
    edition("Spider-Man 2", r"spider-man", r"スパイダー\W?マン|spider\W?man"),
    edition("30th Anniversary", r"30th anniversary", r"30\s*周年|30th"),
    edition("500 Million", r"500 million", r"500\s*million|5\s*億|zct2j50"),
    edition("Death Stranding", r"death stranding", r"デス\W?ストランディング|death\s*stranding"),
    edition("Berry Blue", r"berry blue limited", r"ベリー\W?ブルー|berry\s*blue"),
    edition("Sunset Orange", r"sunset orange limited", r"サンセット\W?オレンジ|sunset\s*orange"),
    edition("Metallic Blue", r"metallic blue limited", r"メタリック\W?ブルー|metallic\s*blue"),
    edition("Slime", r"slime controller", r"スライム|slime"),
]
EDITION_WORDING = re.compile(r"edition|limited|anniversary|hunters model|rathalos|限定|エディション|周年")
SPECIAL_HARDWARE_WORDING = re.compile(r"限定|エディション|edition|リミテッド|limited|スペシャル|special|特別")
GAME_INCLUDED = re.compile(r"ソフト|同梱|カセット|ディスク")


def find_edition(target_model: str) -> Optional[Edition]:
    return next((known for known in EDITIONS if known.target.search(target_model)), None)


def edition_doubt(title: str, target_model: str, kind: str) -> Optional[str]:
    known = find_edition(target_model)
    if known is None:
        if EDITION_WORDING.search(target_model):
            return "Edycja celu nie ma znanych nazw – porównaj ofertę ze zdjęciami tej edycji"
        return None
    if not all(pattern.search(title) for pattern in known.title):
        return f"Tytuł nie potwierdza edycji {known.name} – to może być zwykła wersja"
    if GAME_INCLUDED.search(title):
        return f"Tytuł wymienia grę w zestawie – sprawdź, czy sprzęt to edycja {known.name}"
    if known.named_after_game and kind == "console" and not SPECIAL_HARDWARE_WORDING.search(title):
        return f"Tytuł podaje nazwę gry, ale nie edycję sprzętu {known.name}"
    return None
