import csv
from datetime import datetime
import re
from typing import Any, Dict, List
import feedparser

# 1. Region mapping for codes and names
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

# 2. South Moravian Region districts, towns, and regions
JMK_LOCATIONS: Dict[str, str] = {
    # Districts and sub-regions
    "brněnsko": "Brno-venkov",
    "brno-venkov": "Brno-venkov",
    "znojemsko": "Znojmo",
    "vyškovsko": "Vyškov",
    "hodonínsko": "Hodonín",
    "břeclavsko": "Břeclav",
    "blanensko": "Blansko",
    # Specific municipalities
    "brno": "Brno",
    "blansko": "Blansko",
    "boskovice": "Boskovice",
    "vyškov": "Vyškov",
    "slavkov u brna": "Slavkov u Brna",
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
    "židlochovice": "Židlochovice",
    "pohořelice": "Pohořelice",
}

# 3. Incident severity rules and keywords
SEVERITY_MAPPING: Dict[str, Dict[str, Any]] = {
    # High severity
    "vražda": {"level": 3, "label": "Vysoká"},
    "loupež": {"level": 3, "label": "Vysoká"},
    "střelba": {"level": 3, "label": "Vysoká"},
    "výbuch": {"level": 3, "label": "Vysoká"},
    "pátrání": {"level": 3, "label": "Vysoká"},
    "smrtelná nehoda": {"level": 3, "label": "Vysoká"},
    "zranění": {"level": 3, "label": "Vysoká"},
    # Medium severity
    "nehoda": {"level": 2, "label": "Střední"},
    "havárie": {"level": 2, "label": "Střední"},
    "požár": {"level": 2, "label": "Střední"},
    "krádež": {"level": 2, "label": "Střední"},
    "vloupání": {"level": 2, "label": "Střední"},
    "drogy": {"level": 2, "label": "Střední"},
    "únik": {"level": 2, "label": "Střední"},
    # Low severity
    "podvod": {"level": 1, "label": "Nízká"},
    "podvody": {"level": 1, "label": "Nízká"},
    "úvěr": {"level": 1, "label": "Nízká"},
    "přestupek": {"level": 1, "label": "Nízká"},
    "vandalismus": {"level": 1, "label": "Nízká"},
    "úklid": {"level": 1, "label": "Nízká"},
    "strom": {"level": 1, "label": "Nízká"},
    "technická pomoc": {"level": 1, "label": "Nízká"},
}


def extract_location(categories: List[str], text_content: str) -> str:
    # Check RSS category tags first
    for cat in categories:
        clean_cat = cat.lower().strip()
        if clean_cat in JMK_LOCATIONS:
            return JMK_LOCATIONS[clean_cat]
        if clean_cat.endswith("sko") and len(clean_cat) > 4:
            return clean_cat.capitalize()

    # Fallback to regex text search
    lower_text = text_content.lower()
    for loc_key, loc_name in JMK_LOCATIONS.items():
        if re.search(rf"\b{re.escape(loc_key)}\b", lower_text):
            return loc_name

    # Check for general Czech district patterns like "na Svitavsku", "v obci ..."
    district_match = re.search(r"na\s+([a-záčďéěíňóřšťúůýž]+sku)\b", lower_text)
    if district_match:
        return district_match.group(1).capitalize()

    village_match = re.search(
        r"v obci\s+([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+)", text_content
    )
    if village_match:
        return village_match.group(1)

    return "Nespecifikováno"


def evaluate_severity(
    categories: List[str], text_content: str
) -> Dict[str, Any]:
    combined_tokens = [c.lower() for c in categories]
    text_lower = text_content.lower()

    detected_types = []
    max_level = 1
    max_label = "Nízká"

    for keyword, info in SEVERITY_MAPPING.items():
        if keyword in combined_tokens or re.search(
            rf"\b{re.escape(keyword)}\b", text_lower
        ):
            detected_types.append(keyword)
            if info["level"] > max_level:
                max_level = info["level"]
                max_label = info["label"]

    return {
        "types": ", ".join(detected_types) if detected_types else "jiné",
        "level": max_level,
        "label": max_label,
    }


def parse_feed(
    feed_url: str,
    source_name: str,
    default_region: str = "Nespecifikováno",
) -> List[Dict[str, str]]:
    feed = feedparser.parse(feed_url)
    results = []

    for entry in feed.entries:
        raw_categories = [
            tag.term.strip()
            for tag in entry.get("tags", [])
            if hasattr(tag, "term")
        ]
        title = entry.get("title", "").strip()
        summary = entry.get("summary", "").strip()
        full_text = f"{title} {summary}"

        # Region identification
        detected_region = default_region
        if detected_region == "Nespecifikováno":
            for cat in [c.lower() for c in raw_categories]:
                if cat in REGION_MAPPING:
                    detected_region = REGION_MAPPING[cat]
                    break

        # Location identification
        detected_city = extract_location(raw_categories, full_text)

        # Severity and classification
        severity_data = evaluate_severity(raw_categories, full_text)

        # Timestamp normalization
        published_dt_str = ""
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            dt = datetime(*entry.published_parsed[:6])
            published_dt_str = dt.strftime("%Y-%m-%d %H:%M:%S")

        results.append(
            {
                "ZDROJ": source_name,
                "NÁZEV": title,
                "ČAS": published_dt_str,
                "KRAJ": detected_region,
                "MĚSTO / OKRES": detected_city,
                "TYP PŘESTUPKU": severity_data["types"],
                "ÚROVEŇ NEBEZPEČÍ": f"{severity_data['label']} ({severity_data['level']})",
            }
        )

    return results


def main() -> None:
    output_csv = "incidents.csv"
    all_incidents: List[Dict[str, str]] = []

    # 1. Parse Tydenik Policie
    all_incidents.extend(
        parse_feed(
            feed_url="https://tydenikpolicie.cz/feed/",
            source_name="Týdeník Policie",
        )
    )

    # 2. Parse Pozary.cz (South Moravian Region regional feed)
    all_incidents.extend(
        parse_feed(
            feed_url="https://rss.pozary.cz/jhm/",
            source_name="Požáry.cz (JMK)",
            default_region="Jihomoravský kraj",
        )
    )

    fieldnames = [
        "ZDROJ",
        "NÁZEV",
        "ČAS",
        "KRAJ",
        "MĚSTO / OKRES",
        "TYP PŘESTUPKU",
        "ÚROVEŇ NEBEZPEČÍ",
    ]

    with open(
        output_csv, mode="w", encoding="utf-8-sig", newline=""
    ) as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(all_incidents)

    print(
        f"Zpracováno celkem {len(all_incidents)} událostí ze zdrojů Týdeník Policie a Požáry.cz."
    )
    print(f"Výsledky uloženy do souboru: {output_csv}")


if __name__ == "__main__":
    main()