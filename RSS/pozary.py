import csv
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import urllib.request
import xml.etree.ElementTree as ET
import feedparser

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

# 1. Region mapping for RSS category codes -> Czech region names
REGION_MAPPING: Dict[str, str] = {
    "pha": "Praha",
    "stc": "Středočeský kraj",
    "jhc": "Jihočeský kraj",
    "plk": "Plzeňský kraj",
    "kvk": "Karlovarský kraj",
    "ulk": "Ústecký kraj",
    "lbk": "Liberecký kraj",
    "khk": "Královéhradecký kraj",
    "hkk": "Královéhradecký kraj",
    "pak": "Pardubický kraj",
    "vys": "Kraj Vysočina",
    "jhm": "Jihomoravský kraj",
    "jmk": "Jihomoravský kraj",
    "olk": "Olomoucký kraj",
    "zlk": "Zlínský kraj",
    "msk": "Moravskoslezský kraj",
}

REGION_NAME_TO_CODE: Dict[str, str] = {
    "Praha": "PHA",
    "Hlavní město Praha": "PHA",
    "Středočeský kraj": "STC",
    "Jihočeský kraj": "JHC",
    "Plzeňský kraj": "PLK",
    "Karlovarský kraj": "KVK",
    "Ústecký kraj": "ULK",
    "Liberecký kraj": "LBK",
    "Královéhradecký kraj": "HKK",
    "Pardubický kraj": "PAK",
    "Kraj Vysočina": "VYS",
    "Jihomoravský kraj": "JMK",
    "Olomoucký kraj": "OLK",
    "Zlínský kraj": "ZLK",
    "Moravskoslezský kraj": "MSK",
}

# Region center coordinates (WGS-84) used as fallback
REGION_CENTERS: Dict[str, Tuple[float, float]] = {
    "PHA": (50.0755, 14.4378),
    "STC": (49.9950, 14.5500),
    "JHC": (48.9745, 14.4743),
    "PLK": (49.7384, 13.3736),
    "KVK": (50.2319, 12.8712),
    "ULK": (50.6607, 14.0323),
    "LBK": (50.7663, 15.0543),
    "HKK": (50.2092, 15.8328),
    "PAK": (50.0343, 15.7812),
    "VYS": (49.3961, 15.5912),
    "JMK": (49.1951, 16.6068),
    "OLK": (49.5938, 17.2509),
    "ZLK": (49.2244, 17.6627),
    "MSK": (49.8209, 18.2625),
}

# Coordinates for JMK cities/ORPs, all 14 regional capitals, and major Czech towns/districts
MUNICIPALITY_COORDS: Dict[str, Tuple[float, float]] = {
    # JMK (23 cities/ORPs + districts)
    "Brno": (49.1951, 16.6068),
    "Brno-venkov": (49.1550, 16.5200),
    "Znojmo": (48.8555, 16.0488),
    "Břeclav": (48.7589, 16.8822),
    "Hodonín": (48.8489, 17.1324),
    "Vyškov": (49.2775, 16.9990),
    "Blansko": (49.3631, 16.6445),
    "Boskovice": (49.4875, 16.6600),
    "Tišnov": (49.3490, 16.4250),
    "Hustopeče": (48.9408, 16.7376),
    "Mikulov": (48.8056, 16.6378),
    "Kyjov": (49.0102, 17.1225),
    "Veselí nad Moravou": (48.9536, 17.3765),
    "Kuřim": (49.2986, 16.5314),
    "Modřice": (49.1265, 16.6160),
    "Rajhrad": (49.0850, 16.5950),
    "Slavkov u Brna": (49.1533, 16.8764),
    "Bučovice": (49.1489, 17.0019),
    "Ivančice": (49.1014, 16.3775),
    "Moravský Krumlov": (49.0478, 16.3111),
    "Pohořelice": (48.9831, 16.5244),
    "Rosice": (49.1819, 16.3878),
    "Šlapanice": (49.1686, 16.7272),
    "Židlochovice": (49.0358, 16.6189),
    "Újezd u Brna": (49.1022, 16.7575),
    "Rousínov": (49.2008, 16.8825),
    "Strážnice": (48.9014, 17.3172),
    "Nové Bránice": (49.0672, 16.4306),
    "Letovice": (49.5469, 16.5747),
    "Adamov": (49.3014, 16.6519),
    "Velké Pavlovice": (48.9044, 16.8197),
    "Valtice": (48.7406, 16.7556),
    "Podivín": (48.8286, 16.8492),
    "Klobouky u Brna": (48.9956, 16.8586),
    "Oslavany": (49.1244, 16.3372),
    "Babice u Rosic": (49.1900, 16.3600),
    # Regional capitals & major Czech towns/districts
    "Praha": (50.0755, 14.4378),
    "Kladno": (50.1473, 14.1028),
    "Mladá Boleslav": (50.4114, 14.9032),
    "Příbram": (49.6899, 14.0104),
    "Kolín": (50.0281, 15.2006),
    "Kutná Hora": (49.9484, 15.2682),
    "Beroun": (49.9638, 14.0720),
    "Benešov": (49.7816, 14.6870),
    "České Budějovice": (48.9745, 14.4743),
    "Tábor": (49.4144, 14.6578),
    "Písek": (49.3088, 14.1475),
    "Strakonice": (49.2614, 13.9024),
    "Jindřichův Hradec": (49.1440, 15.0030),
    "Český Krumlov": (48.8109, 14.3152),
    "Plzeň": (49.7384, 13.3736),
    "Klatovy": (49.3955, 13.2951),
    "Rokycany": (49.7427, 13.5946),
    "Tachov": (49.7953, 12.6337),
    "Domažlice": (49.4405, 12.9298),
    "Karlovy Vary": (50.2319, 12.8712),
    "Cheb": (50.0796, 12.3739),
    "Sokolov": (50.1813, 12.6401),
    "Ústí nad Labem": (50.6607, 14.0323),
    "Most": (50.5030, 13.6362),
    "Teplice": (50.6404, 13.8245),
    "Děčín": (50.7822, 14.2148),
    "Chomutov": (50.4605, 13.4178),
    "Litoměřice": (50.5335, 14.1319),
    "České Švýcarsko": (50.8800, 14.3900),
    "Liberec": (50.7663, 15.0543),
    "Jablonec nad Nisou": (50.7221, 15.1703),
    "Česká Lípa": (50.6855, 14.5376),
    "Semily": (50.6019, 15.3356),
    "Hradec Králové": (50.2092, 15.8328),
    "Trutnov": (50.5610, 15.9127),
    "Náchod": (50.4167, 16.1631),
    "Jičín": (50.4372, 15.3516),
    "Pardubice": (50.0343, 15.7812),
    "Chrudim": (49.9511, 15.7956),
    "Svitavy": (49.7559, 16.4683),
    "Ústí nad Orlicí": (49.9739, 16.3936),
    "Jihlava": (49.3961, 15.5912),
    "Žďár nad Sázavou": (49.5626, 15.9392),
    "Havlíčkův Brod": (49.6078, 15.5807),
    "Třebíč": (49.2149, 15.8817),
    "Pelhřimov": (49.4313, 15.2234),
    "Olomouc": (49.5938, 17.2509),
    "Tršice": (49.5389, 17.4278),
    "Přerov": (49.4554, 17.4509),
    "Prostějov": (49.4719, 17.1118),
    "Šumperk": (49.9653, 16.9706),
    "Jeseník": (50.2294, 17.2046),
    "Zlín": (49.2244, 17.6627),
    "Kroměříž": (49.2979, 17.3931),
    "Vsetín": (49.3387, 17.9962),
    "Uherské Hradiště": (49.0698, 17.4597),
    "Ostrava": (49.8209, 18.2625),
    "Opava": (49.9387, 17.9026),
    "Karviná": (49.8540, 18.5417),
    "Frýdek-Místek": (49.6819, 18.3673),
    "Nový Jičín": (49.5944, 18.0103),
    "Bruntál": (49.9884, 17.4647),
    "Havířov": (49.7798, 18.4369),
}

# 2. Location regex patterns (South Moravian Region + major Czech towns/districts)
# Ordered from most specific (multi-word / sub-regions) to general.
LOCATION_PATTERNS: List[Tuple[str, str]] = [
    # JMK districts and sub-regions
    (r"\bbrno-venkov\w*\b", "Brno-venkov"),
    (r"\bbrněnsk\w*\b", "Brno-venkov"),
    (r"\bznojemsk\w*\b", "Znojmo"),
    (r"\bvyškovsk\w*\b", "Vyškov"),
    (r"\bhodonínsk\w*\b", "Hodonín"),
    (r"\bbřeclavsk\w*\b", "Břeclav"),
    (r"\bblanensk\w*\b", "Blansko"),
    # JMK specific municipalities
    (r"\bbabic\w*\s+u\s+rosic\b", "Babice u Rosic"),
    (r"\bslavkov\w*\s+u\s+brna\b", "Slavkov u Brna"),
    (r"\bslavkov\w*\b", "Slavkov u Brna"),
    (r"\bújezd\w*\s+u\s+brna\b", "Újezd u Brna"),
    (r"\bklobouk\w*\s+u\s+brna\b", "Klobouky u Brna"),
    (r"\bmoravsk\w*\s+krumlov\w*\b", "Moravský Krumlov"),
    (r"\bveselí\s+nad\s+moravou\b", "Veselí nad Moravou"),
    (r"\bnov\w*\s+bránic\w*\b", "Nové Bránice"),
    (r"\bvelk\w*\s+pavlovic\w*\b", "Velké Pavlovice"),
    (r"\bžidlochovic\w*\b", "Židlochovice"),
    (r"\bpohořelic\w*\b", "Pohořelice"),
    (r"\bšlapanic\w*\b", "Šlapanice"),
    (r"\bivančic\w*\b", "Ivančice"),
    (r"\bboskovic\w*\b", "Boskovice"),
    (r"\bbučovic\w*\b", "Bučovice"),
    (r"\bhustopeč\w*\b", "Hustopeče"),
    (r"\brosic\w*\b", "Rosice"),
    (r"\brousínov\w*\b", "Rousínov"),
    (r"\bstrážnic\w*\b", "Strážnice"),
    (r"\bpodivín\w*\b", "Podivín"),
    (r"\bvaltic\w*\b", "Valtice"),
    (r"\boslavan\w*\b", "Oslavany"),
    (r"\bletovic\w*\b", "Letovice"),
    (r"\badamov\w*\b", "Adamov"),
    (r"\bmodřic\w*\b", "Modřice"),
    (r"\brajhrad\w*\b", "Rajhrad"),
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
    # Czech regional capitals & districts
    (r"\bžďár\w*\s+nad\s+sázavou\b|\bžďársk\w*\b", "Žďár nad Sázavou"),
    (r"\bhavlíčkov\w*\s+brod\w*\b|\bhavlíčkobrodsk\w*\b", "Havlíčkův Brod"),
    (r"\bmlad\w*\s+boleslav\w*\b", "Mladá Boleslav"),
    (r"\bkutn\w*\s+hor\w*\b", "Kutná Hora"),
    (r"\bčesk\w*\s+budějovic\w*\b|\bbudějovick\w*\b", "České Budějovice"),
    (r"\bčesk\w*\s+krumlov\w*\b", "Český Krumlov"),
    (r"\bčesk\w*\s+líp\w*\b", "Česká Lípa"),
    (r"\bčesk\w*\s+švýcarsk\w*\b", "České Švýcarsko"),
    (r"\bjindřichov\w*\s+hradc\w*\b|\bjindřichův\s+hradec\b", "Jindřichův Hradec"),
    (r"\bkarlov\w*\s+var\w*\b|\bkarlovarsk\w*\b", "Karlovy Vary"),
    (r"\bústí\s+nad\s+labem\b|\bústeck\w*\b", "Ústí nad Labem"),
    (r"\bústí\s+nad\s+orlicí\b", "Ústí nad Orlicí"),
    (r"\bhradec\s+králové\b|\bkrálovéhradeck\w*\b", "Hradec Králové"),
    (r"\bjablonec\s+nad\s+nisou\b|\bjabloneck\w*\b", "Jablonec nad Nisou"),
    (r"\buhersk\w*\s+hradišt\w*\b", "Uherské Hradiště"),
    (r"\bfrýd\w*-míst\w*\b|\bfrýdeck\w*\b", "Frýdek-Místek"),
    (r"\bnov\w*\s+jičín\w*\b|\bnovojičínsk\w*\b", "Nový Jičín"),
    (r"\bprah\w*\b|\bpražsk\w*\b", "Praha"),
    (r"\bkladn\w*\b|\bkladensk\w*\b", "Kladno"),
    (r"\bpříbram\w*\b", "Příbram"),
    (r"\bkolín\w*\b", "Kolín"),
    (r"\bberoun\w*\b", "Beroun"),
    (r"\bbenešov\w*\b", "Benešov"),
    (r"\btábor\w*\b", "Tábor"),
    (r"\bpísk\w*\b|\bpísek\b|\bpíseck\w*\b", "Písek"),
    (r"\bstrakonic\w*\b|\bstrakonick\w*\b", "Strakonice"),
    (r"\bplzn\w*\b|\bplzeň\b|\bplzeňsk\w*\b", "Plzeň"),
    (r"\bklatov\w*\b", "Klatovy"),
    (r"\brokycan\w*\b", "Rokycany"),
    (r"\btachov\w*\b", "Tachov"),
    (r"\bdomažlic\w*\b", "Domažlice"),
    (r"\bcheb\w*\b", "Cheb"),
    (r"\bsokolov\w*\b", "Sokolov"),
    (r"\bmost[eu]?\b|\bmosteck\w*\b", "Most"),
    (r"\bteplic\w*\b", "Teplice"),
    (r"\bděčín\w*\b", "Děčín"),
    (r"\bchomutov\w*\b", "Chomutov"),
    (r"\blitoměřic\w*\b", "Litoměřice"),
    (r"\bliberc\w*\b|\bliberk?\w*\b|\bliberect\w*\b", "Liberec"),
    (r"\bsemil\w*\b", "Semily"),
    (r"\btrutnov\w*\b", "Trutnov"),
    (r"\bnáchod\w*\b", "Náchod"),
    (r"\bjičín\w*\b", "Jičín"),
    (r"\bpardubic\w*\b|\bpardubick\w*\b", "Pardubice"),
    (r"\bchrudim\w*\b", "Chrudim"),
    (r"\bsvitav\w*\b", "Svitavy"),
    (r"\bjihlav\w*\b", "Jihlava"),
    (r"\btřebíč\w*\b", "Třebíč"),
    (r"\bpelhřimov\w*\b", "Pelhřimov"),
    (r"\bolomouc\w*\b|\bolomouck\w*\b", "Olomouc"),
    (r"\btršic\w*\b", "Tršice"),
    (r"\bpřerov\w*\b", "Přerov"),
    (r"\bprostějov\w*\b", "Prostějov"),
    (r"\bšumperk\w*\b|\bšumpersk\w*\b", "Šumperk"),
    (r"\bjeseník\w*\b|\bjesenick\w*\b", "Jeseník"),
    (r"\bzlín\w*\b", "Zlín"),
    (r"\bkroměříž\w*\b", "Kroměříž"),
    (r"\bvsetín\w*\b", "Vsetín"),
    (r"\bostrav\w*\b", "Ostrava"),
    (r"\bopav\w*\b", "Opava"),
    (r"\bkarvin\w*\b", "Karviná"),
    (r"\bbruntál\w*\b", "Bruntál"),
    (r"\bhavířov\w*\b", "Havířov"),
]

# 3. Incident severity rules with Czech inflection-aware regex patterns
SEVERITY_RULES: List[Dict[str, Any]] = [
    # High severity (3)
    {"name": "vražda", "level": 3, "label": "Vysoká", "cat": "kriminalita", "pattern": r"\bvražd\w*\b"},
    {"name": "loupež", "level": 3, "label": "Vysoká", "cat": "kriminalita", "pattern": r"\bloupež\w*\b"},
    {"name": "střelba", "level": 3, "label": "Vysoká", "cat": "kriminalita", "pattern": r"\bstřelb\w*\b"},
    {"name": "výbuch", "level": 3, "label": "Vysoká", "cat": "požár", "pattern": r"\bvýbuch\w*\b"},
    {"name": "pátrání", "level": 3, "label": "Vysoká", "cat": "pohřešovaní", "pattern": r"\b(?:pátrán\w*|pohřešov\w*|zmizel\w*)\b"},
    {"name": "úmrtí", "level": 3, "label": "Vysoká", "cat": "nehoda", "pattern": r"\b(?:smrteln\w*|zemřel\w*|úmrtí\w*|usmrcen\w*|vyžádal\w*\s+život\w*)\b"},
    {"name": "zástava oběhu", "level": 3, "label": "Vysoká", "cat": "nehoda", "pattern": r"\b(?:zástav\w*\s+oběh\w*|resuscit\w*)\b"},
    {"name": "zranění", "level": 3, "label": "Vysoká", "cat": "nehoda", "pattern": r"\b(?:zraněn\w*|poraněn\w*)\b"},
    # Medium severity (2)
    {"name": "požár", "level": 2, "label": "Střední", "cat": "požár", "pattern": r"\bpožár\w*\b"},
    {"name": "nehoda", "level": 2, "label": "Střední", "cat": "nehoda", "pattern": r"\b(?:nehod\w*|srazil\w*|srážk\w*|střet\w*|havarov\w*)\b"},
    {"name": "havárie", "level": 2, "label": "Střední", "cat": "nehoda", "pattern": r"\bhavári\w*\b"},
    {"name": "krádež", "level": 2, "label": "Střední", "cat": "kriminalita", "pattern": r"\b(?:krádež\w*|ukrad\w*|kraden\w*|zloděj\w*)\b"},
    {"name": "vloupání", "level": 2, "label": "Střední", "cat": "kriminalita", "pattern": r"\b(?:vloupán\w*|vloupal\w*)\b"},
    {"name": "drogy", "level": 2, "label": "Střední", "cat": "kriminalita", "pattern": r"\b(?:drog\w*|omamn\w*|pervitin\w*|marihuan\w*)\b"},
    {"name": "únik", "level": 2, "label": "Střední", "cat": "požár", "pattern": r"\b(?:únik\w*|unikl\w*|unikaj\w*)\b"},
    # Low severity (1)
    {"name": "podvod", "level": 1, "label": "Nízká", "cat": "kriminalita", "pattern": r"\bpodvod\w*\b"},
    {"name": "úvěr", "level": 1, "label": "Nízká", "cat": "kriminalita", "pattern": r"\búvěr\w*\b"},
    {"name": "přestupek", "level": 1, "label": "Nízká", "cat": "kriminalita", "pattern": r"\bpřestupk\w*\b"},
    {"name": "vandalismus", "level": 1, "label": "Nízká", "cat": "kriminalita", "pattern": r"\b(?:vandal\w*|poškodil\w*|poškozen\w*)\b"},
    {"name": "úklid", "level": 1, "label": "Nízká", "cat": "nehoda", "pattern": r"\b(?:úklid\w*|uklíz\w*)\b"},
    {"name": "strom", "level": 1, "label": "Nízká", "cat": "počasí", "pattern": r"\b(?:strom\w*|větv\w*)\b"},
    {"name": "technická pomoc", "level": 1, "label": "Nízká", "cat": "požár", "pattern": r"\btechnick\w*\s+pomoc\w*\b"},
]


def normalize_text(text: str) -> str:
    """Replace non-breaking spaces and collapse whitespace."""
    return re.sub(r"\s+", " ", text or "").strip()


def strip_html(text: str) -> str:
    """Remove HTML tags and unescape HTML entities for clean summaries."""
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", text)
    return normalize_text(html.unescape(no_tags))


def csv_safe(text: str) -> str:
    """Sanitize newlines and semicolons for semicolon-delimited CSV output."""
    return normalize_text(text).replace(";", ",")


def extract_location(categories: List[str], text_content: str) -> str:
    clean_text = normalize_text(text_content)
    lower_text = clean_text.lower()

    # 1. Check RSS category tags first
    for cat in categories:
        clean_cat = normalize_text(cat).lower()
        for pattern, loc_name in LOCATION_PATTERNS:
            if re.search(pattern, clean_cat):
                return loc_name
        if clean_cat.endswith("sko") and len(clean_cat) > 4:
            return clean_cat.capitalize()

    # 2. Check known Czech municipalities and districts in text
    for pattern, loc_name in LOCATION_PATTERNS:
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
    max_severity_en = "LOW"

    for rule in SEVERITY_RULES:
        if re.search(rule["pattern"], combined_text):
            detected_types.append(rule["name"])
            if rule["level"] > max_level:
                max_level = rule["level"]
                max_label = rule["label"]
                max_severity_en = {3: "HIGH", 2: "MEDIUM", 1: "LOW"}[max_level]

    return {
        "types": ", ".join(detected_types) if detected_types else "jiné",
        "type_list": detected_types,
        "level": max_level,
        "label": max_label,
        "severity_en": max_severity_en,
    }


def resolve_app_category(detected_types: List[str], combined_text: str, source_code: str) -> str:
    """Map incident keywords to the 5 categories expected by DangerZone UI."""
    low = combined_text.lower()
    if any(k in low for k in ("pohřešov", "pátrání", "pátrají", "zmizel", "hledaná osoba", "hledaný")):
        return "pohřešovaní"
    if "požár" in detected_types or re.search(r"\bpožár\w*\b|\bvýbuch\w*\b|\búnik\s+plyn", low):
        return "požár"
    if any(t in detected_types for t in ("vražda", "loupež", "střelba", "krádež", "vloupání", "drogy", "podvod", "úvěr", "přestupek", "vandalismus")):
        return "kriminalita"
    if any(t in detected_types for t in ("nehoda", "havárie", "úklid")):
        return "nehoda"
    if source_code == "CHMU_CAP" or any(k in low for k in ("bouřk", "vítr", "vychřic", "náledí", "sníh", "mráz", "povod", "přívalov", "výstrah")):
        return "počasí"
    if "strom" in detected_types:
        return "počasí"
    if source_code == "POZARY_JMK":
        return "požár" if "hoř" in low or "kouř" in low else "nehoda"
    if source_code == "TYDENIK_POLICIE":
        return "kriminalita"
    return "nehoda"


def resolve_coordinates(city: str, region_code: str, seed_key: str) -> Tuple[float, float]:
    """Lookup municipality/region coordinates and apply tiny deterministic jitter."""
    base_coords: Optional[Tuple[float, float]] = None

    if city and city != "Nespecifikováno":
        if city in MUNICIPALITY_COORDS:
            base_coords = MUNICIPALITY_COORDS[city]
        else:
            city_low = city.lower()
            for name, coords in MUNICIPALITY_COORDS.items():
                if name.lower() == city_low or city_low.startswith(name.lower()[:5]):
                    base_coords = coords
                    break

    if base_coords is None:
        base_coords = REGION_CENTERS.get(region_code, REGION_CENTERS["JMK"])

    # Deterministic jitter in [-0.004, +0.004] so overlapping pins stay clickable
    digest = hashlib.sha256(seed_key.encode("utf-8")).digest()
    j_lat = ((digest[0] / 255.0) - 0.5) * 0.008
    j_lon = ((digest[1] / 255.0) - 0.5) * 0.008
    return round(base_coords[0] + j_lat, 5), round(base_coords[1] + j_lon, 5)


def make_incident_id(source_code: str, source_id: str) -> str:
    h = hashlib.sha1(f"{source_code}:{source_id}".encode("utf-8")).hexdigest()[:12]
    return f"live-{source_code.lower()}-{h}"


def parse_feed(
    feed_url: str,
    source_name: str,
    source_code: str,
    default_region: str = "Nespecifikováno",
) -> Tuple[List[Dict[str, str]], List[Dict[str, Any]]]:
    feed = feedparser.parse(feed_url)
    csv_rows: List[Dict[str, str]] = []
    json_items: List[Dict[str, Any]] = []

    for entry in feed.entries:
        raw_categories = [
            tag.term.strip()
            for tag in entry.get("tags", [])
            if hasattr(tag, "term")
        ]
        title = normalize_text(entry.get("title", ""))
        raw_summary = entry.get("summary", "") or entry.get("description", "")
        summary_clean = strip_html(raw_summary)
        full_text = f"{title} {summary_clean}"
        link = entry.get("link", "") or feed_url
        source_id = entry.get("id", "") or link or title

        # Region identification
        detected_region = default_region
        if detected_region == "Nespecifikováno":
            for cat in [c.lower() for c in raw_categories]:
                if cat in REGION_MAPPING:
                    detected_region = REGION_MAPPING[cat]
                    break

        # Location identification
        detected_city = extract_location(raw_categories, full_text)

        # Infer region if still unspecified based on known JMK cities
        if detected_region == "Nespecifikováno" and detected_city in {
            "Brno", "Brno-venkov", "Znojmo", "Břeclav", "Hodonín", "Vyškov", "Blansko",
            "Boskovice", "Tišnov", "Hustopeče", "Mikulov", "Kyjov", "Veselí nad Moravou",
            "Kuřim", "Modřice", "Rajhrad", "Slavkov u Brna", "Bučovice", "Ivančice",
            "Moravský Krumlov", "Pohořelice", "Rosice", "Šlapanice", "Židlochovice",
        }:
            detected_region = "Jihomoravský kraj"

        region_code = REGION_NAME_TO_CODE.get(detected_region, "JMK" if source_code == "POZARY_JMK" else "PHA")

        # Severity and classification
        severity_data = evaluate_severity(raw_categories, full_text)
        app_category = resolve_app_category(severity_data["type_list"], full_text, source_code)

        # Timestamp normalization
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            dt = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
        else:
            dt = datetime.now(timezone.utc)

        published_dt_str = dt.strftime("%Y-%m-%d %H:%M:%S")
        published_iso = dt.isoformat()
        code_suffix = hashlib.sha1(source_id.encode("utf-8")).hexdigest()[:4].upper()
        inc_code = f"DZ-{dt.strftime('%Y%m%d-%H%M')}-{code_suffix}"

        lat, lon = resolve_coordinates(detected_city, region_code, f"{source_code}:{source_id}:{title}")
        display_municipality = detected_city if detected_city != "Nespecifikováno" else detected_region

        csv_rows.append(
            {
                "ZDROJ": source_name,
                "NÁZEV": csv_safe(title),
                "ČAS": published_dt_str,
                "KRAJ": detected_region,
                "MĚSTO / OKRES": detected_city,
                "TYP PŘESTUPKU": severity_data["types"],
                "ÚROVEŇ NEBEZPEČÍ": f"{severity_data['label']} ({severity_data['level']})",
            }
        )

        json_items.append(
            {
                "id": make_incident_id(source_code, source_id),
                "incident_code": inc_code,
                "title": title,
                "canonical_summary": summary_clean[:500] if summary_clean else title,
                "category": app_category,
                "severity": severity_data["severity_en"],
                "region_code": region_code,
                "municipality": display_municipality,
                "spatial": {
                    "type": "Point",
                    "coordinates": [lon, lat],
                    "latitude": lat,
                    "longitude": lon,
                },
                "status": "ACTIVE",
                "first_seen": published_iso,
                "last_updated": published_iso,
                "event_count": 1,
                "confidence_score": 0.85,
                "source_names": [source_code],
                "source_url": link,
                "sources": [
                    {
                        "source_name": source_code,
                        "source_id": source_id,
                        "source_url": link,
                        "title": title,
                        "published_at": published_iso,
                    }
                ],
                "metadata": {
                    "is_live": True,
                    "source_label": source_name,
                    "region_code": region_code,
                    "detected_types": severity_data["types"],
                    "severity_label": f"{severity_data['label']} ({severity_data['level']})",
                },
            }
        )

    return csv_rows, json_items


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _find_first_text(elem: ET.Element, target_tag: str) -> Optional[str]:
    for child in elem.iter():
        if _strip_ns(child.tag) == target_tag and child.text:
            return child.text.strip()
    return None


def _parse_chmu_cap_center(polygon_str: str) -> Tuple[float, float]:
    lats: List[float] = []
    lons: List[float] = []
    for pt in polygon_str.strip().split():
        parts = pt.split(",")
        if len(parts) == 2:
            try:
                lats.append(float(parts[0]))
                lons.append(float(parts[1]))
            except ValueError:
                continue
    if lats and lons:
        return round(sum(lats) / len(lats), 5), round(sum(lons) / len(lons), 5)
    return REGION_CENTERS["JMK"]


def fetch_chmu_cap_alerts() -> Tuple[List[Dict[str, str]], List[Dict[str, Any]]]:
    """Fetch latest active ČHMÚ CAP XML alert (skips non-warning 'žádná výstraha' alerts)."""
    dir_url = "https://opendata.chmi.cz/meteorology/weather/alerts/cap/"
    csv_rows: List[Dict[str, str]] = []
    json_items: List[Dict[str, Any]] = []

    try:
        req = urllib.request.Request(
            dir_url,
            headers={"User-Agent": "DangerZone-Bot/1.0 (+https://czvok009.github.io/DangerZone/)"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            listing = resp.read().decode("utf-8", errors="ignore")

        files = re.findall(r'href=[\'"](alert_cap_[^\'">]+\.xml)[\'"]', listing)
        if not files:
            return [], []

        latest_file = files[-1]
        xml_url = f"{dir_url}{latest_file}"
        xml_req = urllib.request.Request(
            xml_url,
            headers={"User-Agent": "DangerZone-Bot/1.0 (+https://czvok009.github.io/DangerZone/)"},
        )
        with urllib.request.urlopen(xml_req, timeout=15) as xml_resp:
            raw_xml = xml_resp.read()

        root = ET.fromstring(raw_xml)
        alert_id = _find_first_text(root, "identifier") or latest_file
        status = (_find_first_text(root, "status") or "Actual").lower()
        if status not in ("actual", "system"):
            return [], []

        for info in root.iter():
            if _strip_ns(info.tag) != "info":
                continue
            lang = (_find_first_text(info, "language") or "cs").lower()
            if lang.startswith("en"):
                continue

            event_name = _find_first_text(info, "event") or "Meteorologická výstraha"
            headline = _find_first_text(info, "headline") or event_name
            combined_low = f"{event_name} {headline}".lower()
            if "žádná výstraha" in combined_low or "zadna vystraha" in combined_low:
                continue

            description = _find_first_text(info, "description") or ""
            instruction = _find_first_text(info, "instruction") or ""
            summary = normalize_text(f"{description} Doporučení: {instruction}".strip())
            severity_raw = (_find_first_text(info, "severity") or "Moderate").lower()
            if severity_raw in ("extreme", "severe"):
                sev_en, sev_label, sev_num = "HIGH", "Vysoká", 3
            elif severity_raw == "moderate":
                sev_en, sev_label, sev_num = "MEDIUM", "Střední", 2
            else:
                sev_en, sev_label, sev_num = "LOW", "Nízká", 1

            onset_str = _find_first_text(info, "onset") or _find_first_text(info, "effective")
            if onset_str:
                try:
                    dt = datetime.fromisoformat(onset_str.replace("Z", "+00:00"))
                except ValueError:
                    dt = datetime.now(timezone.utc)
            else:
                dt = datetime.now(timezone.utc)

            for area in info.iter():
                if _strip_ns(area.tag) != "area":
                    continue
                area_desc = _find_first_text(area, "areaDesc") or "Česká republika"
                region_code = "JMK"
                region_name = "Jihomoravský kraj"
                area_low = area_desc.lower()
                for reg_name, reg_code in REGION_NAME_TO_CODE.items():
                    if reg_name.lower().split()[0] in area_low:
                        region_name = reg_name
                        region_code = reg_code
                        break

                poly_str = _find_first_text(area, "polygon")
                if poly_str:
                    lat, lon = _parse_chmu_cap_center(poly_str)
                else:
                    lat, lon = resolve_coordinates(area_desc, region_code, f"CHMU_CAP:{alert_id}:{area_desc}")

                src_id = f"cap_{alert_id}_{hashlib.sha1(area_desc.encode('utf-8')).hexdigest()[:8]}"
                title = f"ČHMÚ: {headline}"
                src_url = "https://www.chmi.cz/aktualni-situace/aktualni-vystrahy"
                published_iso = dt.isoformat()
                published_dt_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                inc_code = f"CAP-{dt.strftime('%Y%m%d-%H%M')}-{hashlib.sha1(src_id.encode('utf-8')).hexdigest()[:4].upper()}"

                csv_rows.append(
                    {
                        "ZDROJ": "ČHMÚ Výstrahy (CAP)",
                        "NÁZEV": csv_safe(title),
                        "ČAS": published_dt_str,
                        "KRAJ": region_name,
                        "MĚSTO / OKRES": csv_safe(area_desc[:80]),
                        "TYP PŘESTUPKU": "počasí, výstraha",
                        "ÚROVEŇ NEBEZPEČÍ": f"{sev_label} ({sev_num})",
                    }
                )
                json_items.append(
                    {
                        "id": make_incident_id("CHMU_CAP", src_id),
                        "incident_code": inc_code,
                        "title": title,
                        "canonical_summary": summary[:500] if summary else title,
                        "category": "počasí",
                        "severity": sev_en,
                        "region_code": region_code,
                        "municipality": area_desc[:100],
                        "spatial": {
                            "type": "Point",
                            "coordinates": [lon, lat],
                            "latitude": lat,
                            "longitude": lon,
                        },
                        "status": "ACTIVE",
                        "first_seen": published_iso,
                        "last_updated": published_iso,
                        "event_count": 1,
                        "confidence_score": 0.95,
                        "source_names": ["CHMU_CAP"],
                        "source_url": src_url,
                        "sources": [
                            {
                                "source_name": "CHMU_CAP",
                                "source_id": src_id,
                                "source_url": src_url,
                                "title": title,
                                "published_at": published_iso,
                            }
                        ],
                        "metadata": {
                            "is_live": True,
                            "source_label": "ČHMÚ Výstrahy (CAP)",
                            "region_code": region_code,
                            "detected_types": "počasí, výstraha",
                            "alert_file": latest_file,
                        },
                    }
                )
                if len(json_items) >= 15:
                    return csv_rows, json_items
    except Exception as exc:
        print(f"[CHMU_CAP] Varování: nepodařilo se stáhnout CAP výstrahy ({exc}).")

    return csv_rows, json_items


def main() -> None:
    output_csv = ROOT_DIR / "incidents.csv"
    output_json = DATA_DIR / "incidents.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    all_csv_rows: List[Dict[str, str]] = []
    all_json_items: List[Dict[str, Any]] = []

    # 1. Parse Týdeník Policie
    c1, j1 = parse_feed(
        feed_url="https://tydenikpolicie.cz/feed/",
        source_name="Týdeník Policie",
        source_code="TYDENIK_POLICIE",
    )
    all_csv_rows.extend(c1)
    all_json_items.extend(j1)

    # 2. Parse Požáry.cz (Jihomoravský kraj)
    c2, j2 = parse_feed(
        feed_url="https://rss.pozary.cz/jhm/",
        source_name="Požáry.cz (JMK)",
        source_code="POZARY_JMK",
        default_region="Jihomoravský kraj",
    )
    all_csv_rows.extend(c2)
    all_json_items.extend(j2)

    # 3. Parse ČHMÚ CAP active weather warnings (best-effort)
    c3, j3 = fetch_chmu_cap_alerts()
    all_csv_rows.extend(c3)
    all_json_items.extend(j3)

    # Sort newest first
    all_csv_rows.sort(key=lambda r: r.get("ČAS", ""), reverse=True)
    all_json_items.sort(key=lambda i: i.get("last_updated", ""), reverse=True)

    fieldnames = [
        "ZDROJ",
        "NÁZEV",
        "ČAS",
        "KRAJ",
        "MĚSTO / OKRES",
        "TYP PŘESTUPKU",
        "ÚROVEŇ NEBEZPEČÍ",
    ]

    with open(output_csv, mode="w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(all_csv_rows)

    with open(output_json, mode="w", encoding="utf-8") as json_file:
        json.dump(all_json_items, json_file, ensure_ascii=False, indent=2)

    print(
        f"Zpracováno celkem {len(all_json_items)} událostí "
        f"(Týdeník Policie: {len(j1)}, Požáry.cz: {len(j2)}, ČHMÚ CAP: {len(j3)})."
    )
    print(f"CSV:  {output_csv}")
    print(f"JSON: {output_json}")


if __name__ == "__main__":
    main()
