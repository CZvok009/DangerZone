import csv
from datetime import datetime
import re
from typing import Any, Dict, List, Tuple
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

# 2. South Moravian Region districts, towns, and regions (stem -> canonical name)
# Ordered from most specific (multi-word / sub-regions) to general so e.g. "Brno-venkov" matches before "Brno".
JMK_LOCATION_PATTERNS: List[Tuple[str, str]] = [
    # Districts and sub-regions
    (r"\bbrno-venkov\w*\b", "Brno-venkov"),
    (r"\bbrněnsk\w*\b", "Brno-venkov"),
    (r"\bznojemsk\w*\b", "Znojmo"),
    (r"\bvyškovsk\w*\b", "Vyškov"),
    (r"\bhodonínsk\w*\b", "Hodonín"),
    (r"\bbřeclavsk\w*\b", "Břeclav"),
    (r"\bblanensk\w*\b", "Blansko"),
    # Specific municipalities (Czech stems covering nominative/locative/genitive)
    (r"\bslavkov\w*\s+u\s+brna\b", "Slavkov u Brna"),
    (r"\bslavkov\w*\b", "Slavkov u Brna"),
    (r"\bújezd\w*\s+u\s+brna\b", "Újezd u Brna"),
    (r"\bmoravsk\w*\s+krumlov\w*\b", "Moravský Krumlov"),
    (r"\bveselí\s+nad\s+moravou\b", "Veselí nad Moravou"),
    (r"\bžidlochovic\w*\b", "Židlochovice"),
    (r"\bpohořelic\w*\b", "Pohořelice"),
    (r"\bšlapanic\w*\b", "Šlapanice"),
    (r"\bivančic\w*\b", "Ivančice"),
    (r"\bboskovic\w*\b", "Boskovice"),
    (r"\bbučovic\w*\b", "Bučovice"),
    (r"\bhustopeč\w*\b", "Hustopeče"),
    (r"\brosic\w*\b", "Rosice"),
    (r"\bblansk\w*\b", "Blansko"),
    (r"\bvyškov\w*\b", "Vyškov"),
    (r"\bkuřim\w*\b", "Kuřim"),
    (r"\btišnov\w*\b", "Tišnov"),
    (r"\bznojm\w*\b", "Znojmo"),
    (r"\bbřeclav\w*\b", "Břeclav"),
    (r"\bmikulov\w*\b", "Mikulov"),
    (r"\bhodonín\w*\b", "Hodonín"),
    (r"\bkyjov\w*\b", "Kyjov"),
    (r"\bbrn[oěa]\b|\bbrnem\b", "Brno"),
]

# 3. Incident severity rules with Czech inflection-aware regex patterns
SEVERITY_RULES: List[Dict[str, Any]] = [
    # High severity (3)
    {"name": "vražda", "level": 3, "label": "Vysoká", "pattern": r"\bvražd\w*\b"},
    {"name": "loupež", "level": 3, "label": "Vysoká", "pattern": r"\bloupež\w*\b"},
    {"name": "střelba", "level": 3, "label": "Vysoká", "pattern": r"\bstřelb\w*\b"},
    {"name": "výbuch", "level": 3, "label": "Vysoká", "pattern": r"\bvýbuch\w*\b"},
    {"name": "pátrání", "level": 3, "label": "Vysoká", "pattern": r"\b(?:pátrán\w*|pohřešov\w*|zmizel\w*)\b"},
    {"name": "úmrtí", "level": 3, "label": "Vysoká", "pattern": r"\b(?:smrteln\w*|zemřel\w*|úmrtí\w*|usmrcen\w*|vyžádal\w*\s+život\w*)\b"},
    {"name": "zástava oběhu", "level": 3, "label": "Vysoká", "pattern": r"\b(?:zástav\w*\s+oběh\w*|resuscit\w*)\b"},
    {"name": "zranění", "level": 3, "label": "Vysoká", "pattern": r"\b(?:zraněn\w*|poraněn\w*)\b"},
    # Medium severity (2)
    {"name": "nehoda", "level": 2, "label": "Střední", "pattern": r"\b(?:nehod\w*|srazil\w*|srážk\w*|střet\w*|havarov\w*)\b"},
    {"name": "havárie", "level": 2, "label": "Střední", "pattern": r"\bhavári\w*\b"},
    {"name": "požár", "level": 2, "label": "Střední", "pattern": r"\bpožár\w*\b"},
    {"name": "krádež", "level": 2, "label": "Střední", "pattern": r"\b(?:krádež\w*|ukrad\w*|zloděj\w*)\b"},
    {"name": "vloupání", "level": 2, "label": "Střední", "pattern": r"\b(?:vloupán\w*|vloupal\w*)\b"},
    {"name": "drogy", "level": 2, "label": "Střední", "pattern": r"\b(?:drog\w*|omamn\w*|pervitin\w*|marihuan\w*)\b"},
    {"name": "únik", "level": 2, "label": "Střední", "pattern": r"\b(?:únik\w*|unikl\w*|unikaj\w*)\b"},
    # Low severity (1)
    {"name": "podvod", "level": 1, "label": "Nízká", "pattern": r"\bpodvod\w*\b"},
    {"name": "úvěr", "level": 1, "label": "Nízká", "pattern": r"\búvěr\w*\b"},
    {"name": "přestupek", "level": 1, "label": "Nízká", "pattern": r"\bpřestupk\w*\b"},
    {"name": "vandalismus", "level": 1, "label": "Nízká", "pattern": r"\b(?:vandal\w*|poškodil\w*|poškozen\w*)\b"},
    {"name": "úklid", "level": 1, "label": "Nízká", "pattern": r"\b(?:úklid\w*|uklíz\w*)\b"},
    {"name": "strom", "level": 1, "label": "Nízká", "pattern": r"\b(?:strom\w*|větv\w*)\b"},
    {"name": "technická pomoc", "level": 1, "label": "Nízká", "pattern": r"\btechnick\w*\s+pomoc\w*\b"},
]


def normalize_text(text: str) -> str:
    """Replace non-breaking spaces and collapse whitespace."""
    return re.sub(r"\s+", " ", text).strip()


def extract_location(categories: List[str], text_content: str) -> str:
    clean_text = normalize_text(text_content)
    lower_text = clean_text.lower()

    # 1. Check RSS category tags first
    for cat in categories:
        clean_cat = normalize_text(cat).lower()
        for pattern, loc_name in JMK_LOCATION_PATTERNS:
            if re.search(pattern, clean_cat):
                return loc_name
        if clean_cat.endswith("sko") and len(clean_cat) > 4:
            return clean_cat.capitalize()

    # 2. Check JMK municipalities and districts in text (inflection-aware)
    for pattern, loc_name in JMK_LOCATION_PATTERNS:
        if re.search(pattern, lower_text):
            return loc_name

    # 3. Check for explicit village mention: "v obci <Name>"
    village_match = re.search(
        r"\bv\s+obci\s+([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+(?:\s+[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+)?)",
        clean_text,
    )
    if village_match:
        return village_match.group(1)

    # 4. Check for general Czech district patterns like "na Svitavsku", "na Karvinsku" -> "Svitavsko"
    district_match = re.search(r"\bna\s+([a-záčďéěíňóřšťúůýž]+sk)u\b", lower_text)
    if district_match:
        return f"{district_match.group(1).capitalize()}o"

    # 5. Check for "v katastru <Name>"
    cadastre_match = re.search(
        r"\bv\s+katastru\s+([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+)",
        clean_text,
    )
    if cadastre_match:
        return cadastre_match.group(1)

    return "Nespecifikováno"


def evaluate_severity(
    categories: List[str], text_content: str
) -> Dict[str, Any]:
    combined_text = normalize_text(
        " ".join(categories) + " " + text_content
    ).lower()

    detected_types: List[str] = []
    max_level = 1
    max_label = "Nízká"

    for rule in SEVERITY_RULES:
        if re.search(rule["pattern"], combined_text):
            detected_types.append(rule["name"])
            if rule["level"] > max_level:
                max_level = rule["level"]
                max_label = rule["label"]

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