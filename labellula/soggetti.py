"""Soggetti della foto riconosciuti dal processore (0.4.0): smistatore e pacchetti di specializzazione.

Un solo modello (SigLIP base, Google, Apache 2.0, in formato ONNX quantizzato: circa 100 MB) trasforma la foto
in un vettore, circa 50-100 ms sul processore, senza scheda video. Lo stesso vettore si confronta poi con elenchi
di nomi:

- lo **smistatore**: una trentina di macro-classi (cane, fiori, automobile, computer, spiaggia…); quelle sicure
  finiscono nella scheda come parole generiche, quelle anche solo possibili «innescano» il pacchetto adatto;
- i **pacchetti**: razze di cani e gatti, fiori e piante, alberi, uccelli, marche di auto e moto, mezzi da lavoro,
  computer storici e console, calcolatrici, macchine da scrivere. Un nome si scrive solo se prevale con
  sicurezza sugli altri del pacchetto, altrimenti «(probabile)» o niente.

I nomi dei pacchetti diventano vettori una volta sola (serve il modello dei testi, altri 110 MB, scaricato la
prima volta) e restano in cache. Il vettore di ogni foto si può conservare (`vettori`), così un pacchetto nuovo
si applica a tutto l'archivio senza riaprire le foto.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np

MODELLO = "SigLIP base (google/siglip-base-patch16-224, ONNX)"
_REPO = "https://huggingface.co/Xenova/siglip-base-patch16-224/resolve/4649052661e53c7000355844105f8a1792088239/"
FILE = {   # nome locale: (percorso nel repository, sha256)
    "vision.onnx": ("onnx/vision_model_quantized.onnx", "ef14a954f3d57e1806666432bd9785004c1dc27100aa260eee0cb0f10a5de058"),
    "text.onnx": ("onnx/text_model_quantized.onnx", "ad0329b1f35acc66d8953ff2559ce358da8eb0a7011794cf951523d63a4dbce2"),
    "tokenizer.json": ("tokenizer.json", "4a17c975210be5ab4c36b47d8dae4eefb866dbfb1e676e394aad85dc30a3ae08"),
}
SCALA, BIAS = float(np.exp(4.764997)), -12.932437       # dal modello originale (logit_scale, logit_bias)
LATO = 224
VERSIONE = "s1"            # cambia quando cambiano pacchetti o soglie: le schede si rifanno

MODELLO_FRASE = "a photo of {}."
# Soglie (probabilità SigLIP, indipendenti per ogni nome). SigLIP dà probabilità basse ai nomi generici
# («a flower»: 0,01 su una rosa) e alte a quelli precisi («a pink rose»: 0,70): una classe vale quindi il
# massimo tra le sue frasi generiche e i nomi del suo pacchetto.
SOGLIA_GENERICA = 0.03     # frase generica («a dog») che basta da sola
SOGLIA_NOME = 0.05         # nome del pacchetto scritto come «probabile» (e la classe con lui)
SOGLIA_NOME_CERTO = 0.30   # nome del pacchetto scritto senza «probabile»
SOGLIA_CLASSE_DA_NOME = 0.05   # un nome del pacchetto così probabile basta a dire la classe (anche senza il nome)
PREVALENZA = 0.5           # il nome deve valere almeno metà del suo pacchetto (niente nomi ex aequo)
# Pacchetti di modelli simili tra loro (computer, macchine, auto, moto): il riconoscimento a parole confonde
# facilmente modelli vicini, quindi nomi solo come «probabile» e con una soglia più alta. Per nomi sicuri
# servono esempi veri (le foto di una collezione): idea per la 0.5.0.
PRUDENTI = {"computer", "macchine da ufficio", "auto", "moto"}
SOGLIA_NOME_PRUDENTE = 0.15
# Classi che si somigliano (una tastiera è anche un po' calcolatrice e macchina da scrivere): nello stesso
# gruppo resta la più convincente e le altre solo se valgono almeno metà di quella.
GRUPPI = [{"computer", "console", "calcolatrice", "macchina da scrivere"}, {"auto", "mezzi", "moto"},
          {"fiori", "piante", "alberi"}]

# ---------------------------------------------------------------- smistatore
# chiave: ([frasi in inglese], italiano, inglese, pacchetto o None)
MACRO = {
    "cane": (["a dog", "a puppy"], "cane", "dog", "cani"),
    "gatto": (["a cat", "a kitten"], "gatto", "cat", "gatti"),
    "cavallo": (["a horse"], "cavallo", "horse", None),
    "uccello": (["a bird"], "uccello", "bird", "uccelli"),
    "insetto": (["an insect", "a butterfly"], "insetto", "insect", "insetti"),
    "fiori": (["a flower", "flowers"], "fiori", "flowers", "fiori"),
    "piante": (["a potted plant", "succulent plants"], "piante", "plants", "fiori"),
    "alberi": (["a tree", "trees in a park"], "alberi", "trees", "alberi"),
    "fungo": (["a mushroom"], "fungo", "mushroom", None),
    "auto": (["a car"], "automobile", "car", "auto"),
    "moto": (["a motorcycle", "a scooter"], "moto", "motorcycle", "moto"),
    "mezzi": (["a truck", "a tractor", "a trailer", "a forklift"], "mezzo da lavoro", "work vehicle", "mezzi"),
    "aereo": (["an airplane"], "aereo", "airplane", None),
    "barca": (["a boat"], "barca", "boat", None),
    "treno": (["a train"], "treno", "train", None),
    "bicicletta": (["a bicycle"], "bicicletta", "bicycle", None),
    "computer": (["a computer", "a vintage computer", "a home computer"], "computer", "computer", "computer"),
    "console": (["a video game console"], "console per videogiochi", "video game console", "computer"),
    "calcolatrice": (["a calculator", "a mechanical calculator"], "calcolatrice", "calculator", "macchine da ufficio"),
    "macchina da scrivere": (["a typewriter"], "macchina da scrivere", "typewriter", "macchine da ufficio"),
    "torta": (["a birthday cake", "a cake"], "torta", "cake", None),
    "cibo": (["food on a plate", "a meal"], "cibo", "food", None),
    "spiaggia": (["a beach", "the seaside"], "spiaggia", "beach", None),
    "montagna": (["mountains", "a mountain landscape"], "montagna", "mountains", None),
    "neve": (["snow", "a snowy landscape"], "neve", "snow", None),
    "tramonto": (["a sunset"], "tramonto", "sunset", None),
    "cielo stellato": (["the night sky with stars", "the moon"], "cielo notturno", "night sky", None),
    "chiesa": (["a church", "a church interior"], "chiesa", "church", None),
    "castello": (["a castle"], "castello", "castle", None),
    "documento": (["a document", "a printed page", "a book"], "documento", "document", None),
}

# ---------------------------------------------------------------- pacchetti
# (frase in inglese, nome italiano, nome inglese); la frase va dentro il modello del pacchetto
_CANI = ["Labrador Retriever", "Golden Retriever", "German Shepherd", "Border Collie", "Beagle", "Dachshund",
         "Jack Russell Terrier", "Yorkshire Terrier", "Chihuahua", "Pug", "French Bulldog", "English Bulldog",
         "Boxer", "Rottweiler", "Dobermann", "Great Dane", "Siberian Husky", "Alaskan Malamute", "Bernese Mountain Dog",
         "Saint Bernard", "Cocker Spaniel", "Cavalier King Charles Spaniel", "Poodle", "Maltese", "Shih Tzu",
         "Bichon Frise", "Pomeranian", "Australian Shepherd", "Shetland Sheepdog", "Rough Collie", "Dalmatian",
         "Weimaraner", "English Setter", "Pointer", "Bracco Italiano", "Spinone Italiano", "Lagotto Romagnolo",
         "Maremma Sheepdog", "Cane Corso", "Neapolitan Mastiff", "Volpino Italiano", "Italian Greyhound",
         "Whippet", "Greyhound", "Basset Hound", "Schnauzer", "West Highland White Terrier", "Shiba Inu", "Akita",
         "Samoyed", "Corgi", "Pit Bull Terrier", "Staffordshire Bull Terrier", "Newfoundland", "Chow Chow"]
_GATTI = [("a tabby cat", "gatto tigrato", "tabby cat"), ("a black and white cat", "gatto bianco e nero", "black and white cat"),
          ("a black cat", "gatto nero", "black cat"), ("a ginger cat", "gatto rosso", "ginger cat"),
          ("a white cat", "gatto bianco", "white cat"), ("a calico cat", "gatto calico", "calico cat"),
          ("a Siamese cat", "gatto siamese", "Siamese cat"), ("a Persian cat", "gatto persiano", "Persian cat"),
          ("a Maine Coon cat", "Maine Coon", "Maine Coon"), ("a British Shorthair cat", "British Shorthair", "British Shorthair"),
          ("a Ragdoll cat", "Ragdoll", "Ragdoll"), ("a Bengal cat", "gatto del Bengala", "Bengal cat"),
          ("a Sphynx cat", "Sphynx", "Sphynx")]
_FIORI = [("rose", "rosa"), ("tulip", "tulipano"), ("sunflower", "girasole"), ("daisy", "margherita"),
          ("poppy", "papavero"), ("lavender", "lavanda"), ("orchid", "orchidea"), ("lily", "giglio"),
          ("hydrangea", "ortensia"), ("geranium", "geranio"), ("cyclamen", "ciclamino"), ("camellia", "camelia"),
          ("magnolia", "magnolia"), ("wisteria", "glicine"), ("bougainvillea", "buganvillea"), ("oleander", "oleandro"),
          ("jasmine", "gelsomino"), ("peony", "peonia"), ("iris", "iris"), ("daffodil", "narciso"),
          ("crocus", "croco"), ("hyacinth", "giacinto"), ("primrose", "primula"), ("violet", "viola"),
          ("pansy", "viola del pensiero"), ("dahlia", "dalia"), ("chrysanthemum", "crisantemo"),
          ("carnation", "garofano"), ("gerbera", "gerbera"), ("petunia", "petunia"), ("begonia", "begonia"),
          ("azalea", "azalea"), ("rhododendron", "rododendro"), ("forsythia", "forsizia"), ("lotus", "fior di loto"),
          ("water lily", "ninfea"), ("cherry blossom", "fiori di ciliegio"), ("almond blossom", "fiori di mandorlo"),
          ("edelweiss", "stella alpina"), ("gentian", "genziana"), ("cornflower", "fiordaliso"),
          ("dandelion", "tarassaco"), ("clover", "trifoglio"), ("cactus", "cactus"), ("succulent", "pianta grassa"),
          ("aloe vera", "aloe"), ("fern", "felce"), ("ivy", "edera"), ("basil", "basilico"), ("rosemary", "rosmarino")]
_ALBERI = [("oak tree", "quercia"), ("pine tree", "pino"), ("stone pine", "pino domestico"), ("fir tree", "abete"),
           ("spruce", "abete rosso"), ("larch", "larice"), ("cypress tree", "cipresso"), ("olive tree", "olivo"),
           ("palm tree", "palma"), ("birch tree", "betulla"), ("beech tree", "faggio"), ("chestnut tree", "castagno"),
           ("horse chestnut tree", "ippocastano"), ("plane tree", "platano"), ("poplar tree", "pioppo"),
           ("willow tree", "salice"), ("weeping willow", "salice piangente"), ("maple tree", "acero"),
           ("linden tree", "tiglio"), ("ginkgo tree", "ginkgo"), ("magnolia tree", "magnolia"), ("cedar tree", "cedro"),
           ("sequoia", "sequoia"), ("baobab", "baobab"), ("eucalyptus", "eucalipto"), ("lemon tree", "limone"),
           ("orange tree", "arancio"), ("apple tree", "melo"), ("cherry tree", "ciliegio"), ("fig tree", "fico"),
           ("vineyard", "vigna"), ("bamboo", "bambù"), ("rice paddy", "risaia"), ("cornfield", "campo di mais")]
_UCCELLI = [("sparrow", "passero"), ("European robin", "pettirosso"), ("blackbird", "merlo"),
            ("great tit", "cinciallegra"), ("blue tit", "cinciarella"), ("goldfinch", "cardellino"),
            ("swallow", "rondine"), ("common swift", "rondone"), ("pigeon", "piccione"), ("magpie", "gazza"),
            ("crow", "cornacchia"), ("starling", "storno"), ("seagull", "gabbiano"), ("mallard duck", "germano reale"),
            ("swan", "cigno"), ("goose", "oca"), ("grey heron", "airone cenerino"), ("little egret", "garzetta"),
            ("white stork", "cicogna"), ("flamingo", "fenicottero"), ("cormorant", "cormorano"),
            ("kingfisher", "martin pescatore"), ("hoopoe", "upupa"), ("woodpecker", "picchio"), ("owl", "gufo"),
            ("barn owl", "barbagianni"), ("eagle", "aquila"), ("buzzard", "poiana"), ("kestrel", "gheppio"),
            ("pheasant", "fagiano"), ("chicken", "gallina"), ("rooster", "gallo"), ("peacock", "pavone"),
            ("parrot", "pappagallo"), ("budgerigar", "pappagallino"), ("penguin", "pinguino")]
_INSETTI = [("monarch butterfly", "farfalla monarca"), ("swallowtail butterfly", "macaone"),
            ("cabbage white butterfly", "cavolaia"), ("peacock butterfly", "vanessa io"), ("moth", "falena"),
            ("honey bee", "ape"), ("bumblebee", "bombo"), ("wasp", "vespa"), ("hornet", "calabrone"),
            ("ladybug", "coccinella"), ("dragonfly", "libellula"), ("damselfly", "damigella"),
            ("grasshopper", "cavalletta"), ("praying mantis", "mantide religiosa"), ("ant", "formica"),
            ("stag beetle", "cervo volante"), ("beetle", "coleottero"), ("fly", "mosca"), ("mosquito", "zanzara"),
            ("spider", "ragno"), ("cicada", "cicala"), ("snail", "lumaca"), ("caterpillar", "bruco")]
_AUTO = ["Fiat", "Alfa Romeo", "Lancia", "Ferrari", "Lamborghini", "Maserati", "Abarth", "Volkswagen", "Audi", "BMW",
         "Mercedes-Benz", "Porsche", "Opel", "Ford", "Renault", "Peugeot", "Citroen", "Dacia", "Toyota", "Honda",
         "Nissan", "Mazda", "Suzuki", "Hyundai", "Kia", "Volvo", "Skoda", "Seat", "Mini", "Land Rover", "Jeep",
         "Tesla", "Smart", "Jaguar", "Subaru", "Mitsubishi"]
_AUTO_MODELLI = [("a classic Fiat 500", "Fiat 500 d'epoca"), ("a new Fiat 500", "Fiat 500"), ("a Fiat Panda", "Fiat Panda"),
                 ("a Volkswagen Beetle", "Volkswagen Maggiolino"), ("a Volkswagen camper van", "Volkswagen T1/T2 (pulmino)"),
                 ("a Volkswagen Golf", "Volkswagen Golf"), ("a classic Mini Cooper", "Mini d'epoca"),
                 ("a Citroen 2CV", "Citroën 2CV"), ("a Ferrari sports car", "Ferrari"), ("a Formula 1 car", "auto di Formula 1"),
                 ("a vintage car", "auto d'epoca"), ("a racing car", "auto da corsa")]
_MOTO = [("a Vespa scooter", "Vespa"), ("a Lambretta scooter", "Lambretta"), ("a Ducati motorcycle", "Ducati"),
         ("a Moto Guzzi motorcycle", "Moto Guzzi"), ("an Aprilia motorcycle", "Aprilia"), ("a Harley-Davidson motorcycle", "Harley-Davidson"),
         ("a Honda motorcycle", "Honda"), ("a Yamaha motorcycle", "Yamaha"), ("a Kawasaki motorcycle", "Kawasaki"),
         ("a BMW motorcycle", "BMW"), ("a Piaggio Ape three-wheeler", "Ape Piaggio"), ("a motocross bike", "moto da cross"),
         ("an electric scooter", "monopattino elettrico")]
_MEZZI = [("an agricultural tractor", "trattore"), ("a vintage tractor", "trattore d'epoca"), ("a combine harvester", "mietitrebbia"),
          ("a car trailer", "carrello per auto"), ("a box trailer", "carrello con sponde"), ("a boat trailer", "carrello portabarche"),
          ("a horse trailer", "van per cavalli"), ("a caravan", "roulotte"), ("a camper van", "camper"),
          ("a forklift", "carrello elevatore"), ("an excavator", "escavatore"),
          ("a crane", "gru"), ("a semi-trailer truck", "autoarticolato"), ("a van", "furgone"), ("a bus", "autobus"),
          ("a fire truck", "camion dei pompieri"), ("an ambulance", "ambulanza")]
_COMPUTER = [("Apple II computer", "Apple II"), ("Apple IIc computer", "Apple IIc"), ("Apple Macintosh 128K", "Apple Macintosh (1984)"),
             ("Apple iMac G3", "Apple iMac G3"), ("Apple Lisa", "Apple Lisa"), ("Commodore 64 computer", "Commodore 64"),
             ("Commodore VIC-20", "Commodore VIC-20"), ("Commodore PET 2001 computer with built-in monitor", "Commodore PET"), ("Commodore Amiga 500", "Commodore Amiga 500"),
             ("Commodore 128", "Commodore 128"), ("Commodore 16 computer", "Commodore 16"), ("Sinclair ZX Spectrum computer", "Sinclair ZX Spectrum"),
             ("Sinclair ZX81", "Sinclair ZX81"), ("Sinclair QL", "Sinclair QL"), ("Olivetti Programma 101 computer", "Olivetti Programma 101"),
             ("Olivetti M24", "Olivetti M24"), ("Olivetti M20", "Olivetti M20"), ("Olivetti Elea 9003", "Olivetti Elea 9003"),
             ("IBM Personal Computer 5150", "IBM PC 5150"), ("IBM 5100 or 5110 portable computer with small built-in screen", "IBM 5100/5110"), ("IBM 5114 diskette unit", "IBM 5114 (unità a dischetti)"),
             ("IBM PS/2", "IBM PS/2"), ("IBM ThinkPad laptop", "IBM ThinkPad"), ("Atari 800", "Atari 800"),
             ("Atari ST", "Atari ST"), ("Atari 2600", "Atari 2600"), ("MSX home computer", "MSX"),
             ("Amstrad CPC 464", "Amstrad CPC 464"), ("Texas Instruments TI-99/4A", "TI-99/4A"), ("Osborne 1", "Osborne 1"),
             ("Altair 8800", "Altair 8800"), ("Sol-20 terminal computer", "Sol-20"), ("NeXT Cube", "NeXT Cube"),
             ("Acorn BBC Micro", "BBC Micro"), ("Tandy TRS-80", "TRS-80"), ("Nintendo Entertainment System", "Nintendo NES"),
             ("Nintendo Famicom", "Nintendo Famicom"), ("Nintendo Game Boy", "Nintendo Game Boy"),
             ("Super Nintendo", "Super Nintendo"), ("Nintendo 64", "Nintendo 64"), ("Sega Mega Drive", "Sega Mega Drive"),
             ("Sega Master System", "Sega Master System"), ("Sony PlayStation", "Sony PlayStation"),
             ("Magnavox Odyssey", "Magnavox Odyssey"), ("a mainframe computer", "mainframe"),
             ("a punched card machine", "macchina a schede perforate"), ("a modern desktop computer", "computer moderno"),
             ("a modern laptop", "portatile moderno")]
_CALCOLATRICI = [("HP-35 calculator", "HP-35"), ("HP-12C calculator", "HP-12C"), ("HP-41C calculator", "HP-41C"),
                 ("Texas Instruments TI-30 calculator", "TI-30"), ("Texas Instruments graphing calculator", "calcolatrice grafica Texas Instruments"),
                 ("Casio scientific calculator", "calcolatrice scientifica Casio"), ("Olivetti Divisumma mechanical calculator", "Olivetti Divisumma"),
                 ("Olivetti Summa mechanical adding machine", "Olivetti Summa"), ("Olivetti Logos calculator", "Olivetti Logos"),
                 ("Curta mechanical calculator", "Curta"), ("Brunsviga pinwheel calculator", "calcolatrice a mulinello"),
                 ("Facit mechanical calculator", "Facit"), ("a slide rule", "regolo calcolatore"), ("an abacus", "abaco"),
                 ("a printing calculator", "calcolatrice scrivente"), ("a cash register", "registratore di cassa")]
_SCRIVERE = [("Olivetti Lettera 22 typewriter", "Olivetti Lettera 22"), ("Olivetti Lettera 32 typewriter", "Olivetti Lettera 32"),
             ("Olivetti Valentine red typewriter", "Olivetti Valentine"), ("Olivetti M40 typewriter", "Olivetti M40"),
             ("Olivetti Studio 44 typewriter", "Olivetti Studio 44"), ("Olivetti electric typewriter", "macchina da scrivere elettrica Olivetti"),
             ("IBM Selectric typewriter", "IBM Selectric"), ("Underwood typewriter", "Underwood"), ("Remington typewriter", "Remington"),
             ("Royal typewriter", "Royal"), ("Olympia typewriter", "Olympia"), ("Hermes typewriter", "Hermes"),
             ("Adler typewriter", "Adler"), ("a teleprinter", "telescrivente")]
_ALTRE_MACCHINE = [("Enigma cipher machine", "macchina cifrante Enigma"),
                   ("a telegraph key", "tasto telegrafico"), ("a vintage telephone", "telefono d'epoca"),
                   ("a vintage radio", "radio d'epoca"), ("an oscilloscope", "oscilloscopio"),
                   ("a sewing machine", "macchina da cucire")]


def _pacchetto(voci, modello):
    """[(frase, italiano, inglese)] da elenchi semplici o coppie."""
    out = []
    for v in voci:
        if isinstance(v, str):
            out.append((modello.format(v), v, v))
        elif len(v) == 2:
            out.append((modello.format(v[0]), v[1], v[0].removeprefix("a ").removeprefix("an ")))
        else:
            out.append(v)
    return out


PACCHETTI = {
    "cani": _pacchetto(_CANI, "a {} dog"),
    "gatti": _GATTI,
    "fiori": _pacchetto(_FIORI, "a {}"),
    "alberi": _pacchetto(_ALBERI, "a {}"),
    "uccelli": _pacchetto(_UCCELLI, "a {}"),
    "insetti": _pacchetto(_INSETTI, "a {}"),
    "auto": _pacchetto(_AUTO, "a {} car") + _pacchetto(_AUTO_MODELLI, "{}"),
    "moto": _pacchetto(_MOTO, "{}"),
    "mezzi": _pacchetto(_MEZZI, "{}"),
    "computer": _pacchetto(_COMPUTER, "{}"),
    "macchine da ufficio": _pacchetto(_CALCOLATRICI + _SCRIVERE + _ALTRE_MACCHINE, "{}"),
}


# ---------------------------------------------------------------- modello
def scarica(cartella: Path, testi: bool = True) -> Path:
    """Scarica (la prima volta) i file del modello in `cartella`/siglip, verificandone l'impronta."""
    d = Path(cartella) / "siglip"
    d.mkdir(parents=True, exist_ok=True)
    for nome, (percorso, sha) in FILE.items():
        if nome == "text.onnx" and not testi:
            continue
        p = d / nome
        if p.is_file() and p.stat().st_size > 1000:
            continue
        import requests
        print(f"scarico il modello dei soggetti {nome}…", flush=True)
        tmp = p.with_suffix(".parziale")
        h = hashlib.sha256()
        try:
            with requests.get(_REPO + percorso, stream=True, timeout=60) as r:
                r.raise_for_status()
                with tmp.open("wb") as f:
                    for blocco in r.iter_content(1 << 20):
                        f.write(blocco)
                        h.update(blocco)
            if h.hexdigest() != sha:
                raise RuntimeError("impronta del file diversa da quella attesa")
            tmp.replace(p)
        except Exception as ex:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"Non riesco a scaricare il modello dei soggetti {nome} (la prima volta serve internet): "
                               f"{ex}") from ex
    return d


def _sessione(percorso: Path, thread: int):
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = thread
    o.inter_op_num_threads = 1
    o.log_severity_level = 3
    return ort.InferenceSession(str(percorso), sess_options=o, providers=["CPUExecutionProvider"])


def _norm(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def _firma_testi() -> str:
    dati = json.dumps([MACRO, PACCHETTI, FILE["text.onnx"][1], MODELLO_FRASE], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(dati.encode()).hexdigest()[:16]


def vettori_testi(cartella: Path, thread: int = 2) -> Path:
    """Calcola (una volta) i vettori di tutte le frasi di smistatore e pacchetti; restituisce il file .npz."""
    d = Path(cartella) / "siglip"
    out = d / f"testi-{VERSIONE}-{_firma_testi()}.npz"
    if out.is_file():
        return out
    scarica(cartella, testi=True)
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(d / "tokenizer.json"))
    sess = _sessione(d / "text.onnx", thread)
    frasi = sorted({f for v in MACRO.values() for f in v[0]} | {f for p in PACCHETTI.values() for f, _, _ in p})

    def ids(frase):
        s = re.sub(r"[^\w\s-]", "", MODELLO_FRASE.format(frase).lower())
        x = tok.encode(s).ids[:64]
        return x + [1] * (64 - len(x))           # SigLIP: sempre 64 token, completati con </s>
    vet = []
    for i in range(0, len(frasi), 32):
        blocco = np.array([ids(f) for f in frasi[i:i + 32]], dtype=np.int64)
        vet.append(sess.run(None, {"input_ids": blocco})[1])
    v = _norm(np.concatenate(vet)).astype(np.float32)
    tmp = out.with_suffix(".parziale.npz")
    np.savez(tmp, frasi=np.array(frasi), vettori=v)
    tmp.replace(out)
    return out


class Soggetti:
    """Il modello delle immagini più i vettori dei testi: `analizza(im)` → (soggetti, vettore della foto)."""

    def __init__(self, cartella: Path, thread: int = 2):
        d = scarica(cartella, testi=False)
        z = np.load(vettori_testi(cartella, thread))
        self.indice = {str(f): i for i, f in enumerate(z["frasi"])}
        self.testi = z["vettori"]
        self.sess = _sessione(d / "vision.onnx", thread)

    def vettore(self, im) -> np.ndarray:
        im = im.convert("RGB")
        w, h = im.size
        f = max(1, min(w, h) // (LATO * 2))
        if f > 1:
            im = im.reduce(f)                         # prima una riduzione veloce, poi quella buona
        from PIL import Image
        a = np.asarray(im.resize((LATO, LATO), Image.BICUBIC), dtype=np.float32) / 127.5 - 1.0
        v = self.sess.run(None, {"pixel_values": a.transpose(2, 0, 1)[None]})[1][0]
        return _norm(v).astype(np.float32)

    def probabilita(self, v: np.ndarray, frasi: list[str]) -> np.ndarray:
        t = self.testi[[self.indice[f] for f in frasi]]
        return 1 / (1 + np.exp(-(SCALA * (t @ v) + BIAS)))

    def logit(self, v, frasi):
        return SCALA * (self.testi[[self.indice[f] for f in frasi]] @ v) + BIAS

    def analizza(self, im, salta: bool = False) -> tuple[list[dict], np.ndarray | None]:
        if salta:
            return [], None
        v = self.vettore(im)
        return riconosci(self, v), v


def riconosci(m: Soggetti, v: np.ndarray) -> list[dict]:
    """[{classe, it, en, p, nome_it, nome_en, certo}] dal vettore della foto, ordinati per probabilità."""
    pacchetti = {}
    for pac, voci in PACCHETTI.items():                # tutti i nomi: sono solo prodotti scalari
        lg = m.logit(v, [f for f, _, _ in voci])
        pr = 1 / (1 + np.exp(-lg))
        quota = np.exp(lg - lg.max())
        quota /= quota.sum()
        i = int(np.argmax(lg))
        pacchetti[pac] = (float(pr[i]), float(quota[i]), voci[i])
    out, usati = [], set()
    generiche = {k: float(m.probabilita(v, f).max()) for k, (f, *_ ) in MACRO.items()}
    for k in sorted(MACRO, key=lambda k: -generiche[k]):
        frasi, it, en, pac = MACRO[k]
        p = generiche[k]
        voce = {"classe": k, "it": it, "en": en, "p": p, "nome_it": "", "nome_en": "", "certo": False}
        da_nome = False
        if pac and pac not in usati:
            pn, quota, (_, nome_it, nome_en) = pacchetti[pac]
            if pn >= SOGLIA_CLASSE_DA_NOME:
                usati.add(pac)                         # un pacchetto condiviso (fiori/piante) conta una volta
                voce["p"], da_nome = max(p, pn), True
                prudente = pac in PRUDENTI
                if pn >= (SOGLIA_NOME_PRUDENTE if prudente else SOGLIA_NOME) and quota >= PREVALENZA:
                    voce.update(nome_it=nome_it, nome_en=nome_en, certo=not prudente and pn >= SOGLIA_NOME_CERTO)
        if voce["p"] >= SOGLIA_GENERICA or da_nome:
            out.append(voce)
    for g in GRUPPI:
        nel = [x for x in out if x["classe"] in g]
        if len(nel) > 1:
            top = max(x["p"] for x in nel)
            out = [x for x in out if x["classe"] not in g or x["p"] >= top / 2]
    out.sort(key=lambda x: -x["p"])
    return out


def testo_soggetti(voci: list[dict], lingua: str = "it") -> str | None:
    """«cane (Labrador Retriever); fiori (girasole, probabile); spiaggia» o None se non c'è niente."""
    if not voci:
        return None
    en = lingua not in ("", "it")
    parti, visti = [], set()
    for x in voci:
        gen = x["en"] if en else x["it"]
        nome = x["nome_en"] if en else x["nome_it"]
        if nome:
            if nome in visti:
                continue
            visti.add(nome)
            parti.append(f"{gen} ({nome}{'' if x['certo'] else (', probable' if en else ', probabile')})")
        else:
            parti.append(gen)
    return "; ".join(parti)
