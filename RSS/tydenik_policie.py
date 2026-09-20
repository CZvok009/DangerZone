import csv
from datetime import datetime
import re
from typing import Dict, List, Optional
import feedparser

# 1. Mapování kódů krajů
REGION_MAPPING: Dict[str, str] = {
    "pha": "Praha",
    "stc": "Středočeský kraj",
    "jhc": "Jihočeský kraj",
    "plk": "Plzeňský kraj",
    "kvk": "Karlovarský kraj",
    "ulk": "Ústecký kraj",
    "lbk": "Liberecký kraj",
    "khk": "Královéhradecký kraj",
    "pak": "Pardubický kraj",
    "vys": "Kraj Vysočina",
    "jhm": "Jihomoravský kraj",
    "olk": "Olomoucký kraj",
    "zlk": "Zlínský kraj",
    "msk": "Moravskoslezský kraj",
}

# 2. Slovník okresů a významných měst pro Jihomoravský kraj (a okolí)
JMK_LOCATIONS: Dict[str, str] = {
    # Okresy a oblasti JMK
    "brněnsko": "Brno-venkov",
    "brno-venkov": "Brno-venkov",
    "znojemsko": "Znojmo",
    "vyškovsko": "Vyškov",
    "hodonínsko": "Hodonín",
    "břeclavsko": "Břeclav",
    "blanensko": "Blansko",
    # Města JMK
    "brno": "Brno",
    "blansko": "Blansko",
    "boskovice": "Boskovice",
    "vyškov": "Vyškov",
    "slavkov": "Slavkov u Brna",
    "bučovice": "Bučovice",
    "šlapanice": "Šlapanice",
    "kuřim": "Kuřim",
    "tišnov": "Tišnov",
    "rosice": "Rosice",
    "ivančice": "Ivančice",
    "znojmo": "Znojmo",
    "moravský krumlov": "Moravský Krumlov",
    "břeclav": "Břeclav",
    "mikulov": "Mikulov",
    "hustopeče": "Hustopeče",
    "hodonín": "Hodonín",
    "kyjov": "Kyjov",
    "veselí nad moravou": "Veselí nad Moravou",
    # Chrudimsko a další pro testování z feedu
    "chrudimsko": "Chrudim",
    "písecko": "Písek",
}

# 3. Klasifikace závažnosti incidentu
SEVERITY_MAPPING: Dict[str, Dict[str, any]] = {
    "vražda": {"level": 3, "label": "Vysoká"},
    "loupež": {"level": 3, "label": "Vysoká"},
    "střelba": {"level": 3, "label": "Vysoká"},
    "výbuch": {"level": 3, "label": "Vysoká"},
    "pátrání": {"level": 3, "label": "Vysoká"},
    "smrtelná nehoda": {"level": 3, "label": "Vysoká"},
    "nehoda": {"level": 2, "label": "Střední"},
    "havárie": {"level": 2, "label": "Střední"},
    "požár": {"level": 2, "label": "Střední"},
    "krádež": {"level": 2, "label": "Střední"},
    "vloupání": {"level": 2, "label": "Střední"},
    "drogy": {"level": 2, "label": "Střední"},
    "podvod": {"level": 1, "label": "Nízká"},
    "podvody": {"level": 1, "label": "Nízká"},
    "úvěr": {"level": 1, "label": "Nízká"},
    "přestupek": {"level": 1, "label": "Nízká"},
    "vandalismus": {"level": 1, "label": "Nízká"},
}


def extract_city_or_district(
    categories: List[str], text_content: str
) -> str:
    # 1. Nejprve kontrola tagů category z RSS
    for cat in categories:
        clean_cat = cat.lower().strip()
        if clean_cat in JMK_LOCATIONS:
            return JMK_LOCATIONS[clean_cat]
        # Pokud tag končí na 'sko' (např. 'chrudimsko', 'znojemsko')
        if clean_cat.endswith("sko") and len(clean_cat) > 4:
            return clean_cat.capitalize()

    # 2. Hledání v titulku / perexu
    lower_text = text_content.lower()
    for loc_key, loc_name in JMK_LOCATIONS.items():
        # Kontrola celých slov v textu
        if re.search(rf"\b{re.escape(loc_key)}\b", lower_text):
            return loc_name

    return "Nespecifikováno"


def parse_and_save_to_csv(
    feed_url: str, output_csv_path: str = "incidents.csv"
) -> None:
    feed = feedparser.parse(feed_url)
    rows: List[Dict[str, str]] = []

    for entry in feed.entries:
        # Všechny kategorie z položky
        raw_categories = [
            tag.term.strip()
            for tag in entry.get("tags", [])
            if hasattr(tag, "term")
        ]
        raw_categories_lower = [c.lower() for c in raw_categories]

        # A. Detekce kraje
        detected_region = "Nespecifikováno"
        for cat in raw_categories_lower:
            if cat in REGION_MAPPING:
                detected_region = REGION_MAPPING[cat]
                break

        # B. Detekce města / okresu
        search_text = (
            f"{entry.get('title', '')} {entry.get('summary', '')}"
        )
        detected_location = extract_city_or_district(
            raw_categories, search_text
        )

        # C. Detekce typu a úrovně nebezpečí
        detected_types: List[str] = []
        max_severity_level = 1
        max_severity_label = "Nízká"

        for cat in raw_categories_lower:
            if cat in SEVERITY_MAPPING:
                detected_types.append(cat)
                sev_info = SEVERITY_MAPPING[cat]
                if sev_info["level"] > max_severity_level:
                    max_severity_level = sev_info["level"]
                    max_severity_label = sev_info["label"]

        # D. Čas vzniku
        published_dt_str = ""
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            dt = datetime(*entry.published_parsed[:6])
            published_dt_str = dt.strftime("%Y-%m-%d %H:%M:%S")

        rows.append(
            {
                "NÁZEV": entry.get("title", "").strip(),
                "ČAS": published_dt_str,
                "KRAJ": detected_region,
                "MĚSTO / OKRES": detected_location,
                "TYP PŘESTUPKU": ", ".join(detected_types)
                if detected_types
                else "jiné",
                "ÚROVEŇ NEBEZPEČÍ": f"{max_severity_label} ({max_severity_level})",
            }
        )

    # Uložení do CSV
    fieldnames = [
        "NÁZEV",
        "ČAS",
        "KRAJ",
        "MĚSTO / OKRES",
        "TYP PŘESTUPKU",
        "ÚROVEŇ NEBEZPEČÍ",
    ]
    with open(
        output_csv_path, mode="w", encoding="utf-8-sig", newline=""
    ) as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    print(
        f"Úspěšně uloženo {len(rows)} záznamů do souboru '{output_csv_path}'."
    )


if __name__ == "__main__":
    parse_and_save_to_csv("https://tydenikpolicie.cz/feed/")