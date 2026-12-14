"""Strumento che ha scattato la foto, dai dati EXIF (marca e modello): nome leggibile e tipo con un'icona.

«NIKON CORPORATION NIKON D750» → «Nikon D750», fotocamera 📷; «Apple iPhone 15 Pro» → telefono 📱;
«ZWO Seestar S50» → telescopio 🔭; «DJI FC3582» → drone 🚁. Serve al filtro «Strumento» della ricerca.
"""
from __future__ import annotations

import re

# tipo → icona (le etichette si traducono nella pagina)
TIPI = {
    "telefono": "📱", "fotocamera": "📷", "drone": "🚁", "telescopio": "🔭", "action": "🎥",
    "scanner": "🖨️", "termocamera": "🌡️", "altro": "📸",
}
ORDINE_TIPI = list(TIPI)

# nomi ufficiali delle marche come compaiono nell'EXIF → nome breve
MARCHE = {
    "nikon corporation": "Nikon", "nikon": "Nikon", "fujifilm": "Fujifilm", "fujifilm corporation": "Fujifilm",
    "olympus imaging corp.": "Olympus", "olympus corporation": "Olympus", "olympus optical co.,ltd": "Olympus",
    "om digital solutions": "OM System", "samsung": "Samsung", "samsung techwin": "Samsung", "sony": "Sony",
    "canon": "Canon", "panasonic": "Panasonic", "apple": "Apple", "google": "Google", "huawei": "Huawei",
    "xiaomi": "Xiaomi", "redmi": "Redmi", "oneplus": "OnePlus", "oppo": "OPPO", "vivo": "vivo", "realme": "realme",
    "motorola": "Motorola", "lg electronics": "LG", "lge": "LG", "hmd global": "Nokia", "nokia": "Nokia",
    "ricoh imaging company, ltd.": "Ricoh", "ricoh": "Ricoh", "pentax corporation": "Pentax",
    "pentax": "Pentax", "eastman kodak company": "Kodak", "kodak": "Kodak", "leica camera ag": "Leica",
    "leica": "Leica", "hasselblad": "Hasselblad", "sigma": "Sigma", "dji": "DJI", "gopro": "GoPro",
    "arashi vision": "Insta360", "insta360": "Insta360", "zwo": "ZWO", "seiko epson corp.": "Epson",
    "epson": "Epson", "konica minolta": "Konica Minolta", "minolta co., ltd.": "Minolta", "casio computer co.,ltd.": "Casio",
    "flir systems": "FLIR", "flir": "FLIR", "asus": "ASUS", "fairphone": "Fairphone", "nothing": "Nothing",
    "honor": "Honor", "zte": "ZTE", "wiko": "Wiko", "blackberry": "BlackBerry", "htc": "HTC",
}

_CHIAVI_MARCHE = sorted(MARCHE, key=len, reverse=True)     # prima le più lunghe: «nikon corporation» prima di «nikon»

_TELESCOPI = re.compile(r"seestar|\bzwo\b|\basi ?\d|\bqhy|dwarf ?(ii|lab|\d)|vespera|stellina|unistellar|celestron|"
                        r"sky-?watcher|svbony|player ?one|touptek|altair ?cam", re.I)
_ACTION = re.compile(r"gopro|insta ?360|osmo|dji action|akaso|\bhero ?\d", re.I)
_DRONI = re.compile(r"\bdji\b|mavic|phantom|\bfc\d{3,4}\b|\bl\d?d-\d|autel|anafi|skydio|parrot", re.I)
_SCANNER = re.compile(r"canoscan|scanner|plustek|perfection|scansnap|\bfi-\d|opticfilm|reflecta|\bv\d{3} photo", re.I)
_TERMICHE = re.compile(r"\bflir\b|hikmicro|infiray|\bseek\b|topdon|thermal|termica", re.I)
_TELEFONI = re.compile(r"iphone|ipad|\bpixel\b|galaxy|\bsm-[a-z]\d|\bgt-[a-z]\d|xiaomi|redmi|\bpoco\b|\bmi \d|"
                       r"huawei|honor|oneplus|oppo|\bvivo\b|realme|motorola|\bmoto [a-z]|nokia|\blg-|\blm-|"
                       r"xperia|\bxq-[a-z]{2}\d|asus_|fairphone|nothing phone|\bzte\b|wiko|blackberry|\bhtc\b|"
                       r"^(google|apple|oneplus|lg) ", re.I)
_FOTOCAMERE = re.compile(r"^(canon|nikon|sony|fujifilm|olympus|om system|panasonic|leica|pentax|ricoh|sigma|"
                         r"hasselblad|kodak|minolta|konica|casio|samsung)\b", re.I)
# telefoni Xiaomi e simili con il solo codice di modello: «Xiaomi M2007J3SY»
_MARCHE_SOLO_TELEFONI = ("xiaomi", "redmi", "huawei", "honor", "oneplus", "oppo", "vivo", "realme", "motorola",
                         "nokia", "lg", "asus", "fairphone", "nothing", "zte", "wiko", "blackberry", "htc", "google")


def nome_strumento(fotocamera: str) -> str:
    """Dalla riga «Fotocamera:» della scheda («NIKON CORPORATION NIKON D750 · 24-70mm») un nome leggibile."""
    # alcuni telefoni riempiono marca e modello di caratteri nulli: «Xiaomi \x00\x00… M2004J19C\x00…»
    testo = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", fotocamera or "")).split(" · ")[0].strip()
    if not testo:
        return ""
    basso = testo.lower()
    chiave = next((k for k in _CHIAVI_MARCHE if basso.startswith(k)), "")
    if not chiave:
        return re.sub(r"\s+", " ", testo)
    marca, resto = MARCHE[chiave], testo[len(chiave):].strip()
    # «Canon Canon EOS R6», «NIKON NIKON D750», «FUJIFILM X-T4»: niente marca ripetuta
    parole_marca = marca.lower().split()
    while resto and resto.split()[0].lower().strip(",.") in parole_marca + ["corporation"]:
        resto = resto.split(" ", 1)[1] if " " in resto else ""
    return f"{marca} {resto}".strip()


def tipo_strumento(nome: str) -> str:
    """Tipo dello strumento dal nome leggibile: telefono, fotocamera, drone, telescopio, action, scanner…"""
    n = nome or ""
    if not n:
        return ""
    if _TELESCOPI.search(n):
        return "telescopio"
    if _TERMICHE.search(n):
        return "termocamera"
    if _ACTION.search(n):
        return "action"
    if _SCANNER.search(n):
        return "scanner"
    if _DRONI.search(n):
        return "drone"
    if _TELEFONI.search(n) or n.lower().split()[0] in _MARCHE_SOLO_TELEFONI:
        return "telefono"
    if _FOTOCAMERE.search(n):
        return "fotocamera"
    return "altro"


def icona(tipo: str) -> str:
    return TIPI.get(tipo, TIPI["altro"])
