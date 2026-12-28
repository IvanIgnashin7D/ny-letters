import csv
import json
import secrets
import string
from pathlib import Path

# ================= НАСТРОЙКИ =================
BASE_URL = (
    "https://ваш-ник.github.io/ny-letters/"  # <-- подставьте ваш адрес GitHub Pages
)

RECIPIENTS_CSV = Path("data.csv")
THEMES_JSON = Path("themes.json")
OUTPUT_JSON = Path("letters.json")
LINKS_CSV = Path("links.csv")

ID_LENGTH = 6
ID_ALPHABET = string.ascii_lowercase + string.digits
# =============================================


def generate_unique_id(existing: set[str]) -> str:
    while True:
        new_id = "".join(secrets.choice(ID_ALPHABET) for _ in range(ID_LENGTH))
        if new_id not in existing:
            existing.add(new_id)
            return new_id


def detect_delimiter(sample: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
        return dialect.delimiter
    except csv.Error:
        return ";" if sample.count(";") > sample.count(",") else ","


def parse_paragraphs(raw: str) -> list[str]:
    if not raw:
        return []
    # Поддерживаем разделитель "||" (приоритетный) или обычные переносы строк
    parts = raw.split("||") if "||" in raw else raw.splitlines()
    return [p.strip() for p in parts if p.strip()]


def parse_signature(raw: str) -> str:
    if not raw:
        return ""
    # Превращаем буквальные "\n" из таблицы в реальные переносы строк
    return raw.replace("\\n", "\n").strip()


def main() -> None:
    if not RECIPIENTS_CSV.exists():
        raise FileNotFoundError(f"Не найден файл таблицы: {RECIPIENTS_CSV}")
    if not THEMES_JSON.exists():
        raise FileNotFoundError(f"Не найден файл тем: {THEMES_JSON}")

    with THEMES_JSON.open("r", encoding="utf-8") as f:
        config = json.load(f)

    themes = config.get("themes", {})
    default_theme = config.get("defaultTheme") or (
        next(iter(themes)) if themes else "classic"
    )
    default_id = config.get("defaultId", "")

    letters: dict[str, dict] = {}
    used_ids: set[str] = set()
    links_rows: list[dict[str, str]] = []

    raw_bytes = RECIPIENTS_CSV.read_bytes()
    try:
        raw_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raw_text = raw_bytes.decode("cp1251")
    delimiter = detect_delimiter(raw_text[:2048])

    reader = csv.DictReader(raw_text.splitlines(), delimiter=delimiter)
    for row_num, row in enumerate(reader, start=2):
        # Пропускаем полностью пустые строки
        if not any((v or "").strip() for v in row.values()):
            continue

        letter_id = (row.get("id") or "").strip()
        if not letter_id:
            letter_id = generate_unique_id(used_ids)
        elif letter_id in used_ids:
            raise ValueError(f"Строка {row_num}: дублирующийся id '{letter_id}'")
        else:
            used_ids.add(letter_id)

        theme = (row.get("theme") or "").strip() or default_theme
        if themes and theme not in themes:
            print(
                f"[!] Строка {row_num}: тема '{theme}' не найдена в {THEMES_JSON}, проверьте название."
            )

        scale_raw = (row.get("bodyFontScale") or "").strip().replace(",", ".")
        body_scale = float(scale_raw) if scale_raw else 1

        salutation = (row.get("salutation") or "").strip()
        name = (row.get("name") or "").strip()
        punctuation = (row.get("punctuation") or "").strip()
        paragraphs = parse_paragraphs(row.get("paragraphs") or "")
        signature = parse_signature(row.get("signature") or "")

        letters[letter_id] = {
            "theme": theme,
            "salutation": salutation,
            "name": name,
            "punctuation": punctuation,
            "paragraphs": paragraphs,
            "signature": signature,
            "bodyFontScale": body_scale,
        }

        url = f"{BASE_URL.rstrip('/')}/?id={letter_id}"
        links_rows.append(
            {
                "id": letter_id,
                "name": name,
                "theme": theme,
                "link": url,
            }
        )

    if not default_id and links_rows:
        default_id = links_rows[0]["id"]

    output_data = {
        "defaultId": default_id,
        "defaultTheme": default_theme,
        "themes": themes,
        "letters": letters,
    }

    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    with LINKS_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["id", "name", "theme", "link"], delimiter=";"
        )
        writer.writeheader()
        writer.writerows(links_rows)

    print(f"Готово! Собрано писем: {len(letters)}")
    print(f"  → {OUTPUT_JSON} (загрузите на GitHub)")
    print(f"  → {LINKS_CSV} (откройте в Excel для рассылки)")


if __name__ == "__main__":
    main()
