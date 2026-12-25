"""Build app/services/data/hanzi_readings.json, the server's Hanzi -> pinyin table.

The table lets pronunciation scoring compare sounds instead of characters. Modern
characters get the readings of the 2013 national standard (通用规范汉字字典): a rare
old reading would hide a wrong tone. Traditional characters, which recognition
sometimes writes, get the general readings. Both lists come from the MIT projects
`pypinyin` and `pypinyin-dict`, which stay development tools: importing pypinyin
on the server would cost about 58 MB.

    pip install pypinyin==0.56.0 pypinyin-dict==0.9.0
    python scripts/build_hanzi_readings.py
"""
import json
import unicodedata
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "app/services/data/hanzi_readings.json"
TONES = {"\u0304": "1", "\u0301": "2", "\u030c": "3", "\u0300": "4"}


def numbered(syllable: str) -> str:
    """lǜ -> lü4, de -> de5."""
    tone, letters = "5", ""
    for char in unicodedata.normalize("NFD", syllable):
        if char in TONES:
            tone = TONES[char]
        else:
            letters += char
    return unicodedata.normalize("NFC", letters) + tone


def traditional(char: str) -> bool:
    """Everyday traditional characters (Big5, level 1)."""
    try:
        return char.encode("big5") < b"\xc9\x40"
    except UnicodeEncodeError:
        return False


def main() -> None:
    from pypinyin.pinyin_dict import pinyin_dict as general
    from pypinyin_dict.pinyin_data.ktghz2013 import pinyin_dict as standard

    table: dict[str, str] = {}
    for code, readings in sorted({**general, **standard}.items()):
        char = chr(code)
        if not "\u4e00" <= char <= "\u9fff" or not (code in standard or traditional(char)):
            continue
        for reading in dict.fromkeys(numbered(value) for value in readings.split(",")):
            if set(reading) & set("aeiouü"):
                table[reading] = table.get(reading, "") + char
    lines = ",\n".join(f"{json.dumps(key, ensure_ascii=False)}:{json.dumps(table[key], ensure_ascii=False)}"
                       for key in sorted(table))
    OUTPUT.write_text("{\n" + lines + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
