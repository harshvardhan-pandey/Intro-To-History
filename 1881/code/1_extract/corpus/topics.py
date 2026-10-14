"""
Topic lexicons and the paragraph tagger.

Each topic maps to a list of regular-expression *stems*. A paragraph is tagged
with a topic if any stem matches. Stems are matched case-insensitively at a
word start (``\\b``), so ``"small[- ]?pox"`` also matches "Small-pox" and
"smallpox", and ``"dispensar"`` matches "dispensary" and "dispensaries".

Edit this file freely: add terms, add whole new topics, or tune existing ones.
After editing, re-tag the corpus without re-extracting anything:

    python build_corpus.py --retag

Notes on spelling
-----------------
Colonial-era sources use variant spellings (Panjab/Punjab, Kanet/Kanait,
Chuhra/Chura, hakim/hakeem) and the OCR introduces errors. Stems are kept
short and permissive on purpose; prefer a few false positives over missed
passages, because every hit carries a page reference you can check.
"""

import re
import unicodedata

TOPICS: dict[str, list[str]] = {
    # --- Disease, infirmity, mortality, medical provision -----------------
    "health": [
        r"health", r"disease", r"diseas", r"sick", r"illness", r"ill-health",
        r"epidemic", r"endemic", r"fever", r"malaria", r"ague", r"cholera",
        r"small[- ]?pox", r"plague", r"leprosy", r"leper", r"goitre", r"goiter",
        r"dysenter", r"diarrh", r"pneumonia", r"consumption", r"phthisis",
        r"syphili", r"venereal", r"itch", r"skin disease", r"ophthalm",
        r"blind", r"deaf", r"dumb", r"deaf[- ]mute", r"insan", r"lunatic",
        r"idiot", r"infirm", r"crippl", r"lame",
        r"death[- ]rate", r"mortality", r"deaths?\b", r"die[ds]?\b", r"dying",
        r"birth[- ]rate", r"still[- ]?born",
        r"vaccin", r"inoculat", r"dispensar", r"hospital", r"medic",
        r"physician", r"doctor", r"surgeon", r"hakim", r"hakeem", r"vaid",
        r"baid\b", r"midwi", r"dai\b", r"sanitar", r"hygien", r"drug",
        r"remed", r"cure[ds]?\b", r"heal", r"famine", r"scarcity", r"starv",
        r"nutrition", r"physique", r"stature", r"longevity", r"old age",
    ],
    # --- Climate, weather, terrain, altitude, water -----------------------
    "climate_environment": [
        r"climat", r"weather", r"rain", r"monsoon", r"snow", r"frost",
        r"cold\b", r"heat\b", r"hot\b", r"temperature", r"season", r"winter",
        r"summer", r"drought", r"flood", r"inundat", r"storm", r"hail",
        r"altitude", r"elevation", r"feet above", r"hill", r"mountain",
        r"himalay", r"valley", r"pass(es)?\b", r"forest", r"jungle",
        r"swamp", r"marsh", r"water[- ]?suppl", r"spring\b", r"springs\b",
        r"well[s]?\b", r"stream", r"river", r"irrigat", r"canal", r"soil",
        r"terrain", r"humid", r"damp", r"dry\b", r"arid", r"desert",
    ],
    # --- Occupation, labour, economy ---------------------------------------
    "occupation": [
        r"occupation", r"employ", r"labour", r"labor", r"work(er|men|man)",
        r"cultivat", r"agricultur", r"husbandm", r"peasant", r"tenant",
        r"landlord", r"land[- ]?owner", r"proprietor", r"plough",
        r"artisan", r"artizan", r"craft", r"weav", r"spinn", r"blacksmith",
        r"smith", r"carpent", r"potter", r"tanner", r"leather", r"shoe[- ]?maker",
        r"barber", r"washerm", r"oil[- ]?press", r"herdsm", r"shepherd",
        r"grazi", r"pastoral", r"cattle", r"sheep", r"goat", r"flock",
        r"trade", r"trader", r"merchant", r"shop[- ]?keeper", r"money[- ]?lend",
        r"pedlar", r"carrier", r"porter", r"menial", r"servant",
        r"scaveng", r"sweeper", r"beggar", r"mendican", r"wage", r"income",
        r"means of subsistence", r"livelihood", r"service\b", r"soldier",
        r"military", r"emigra", r"migra",
    ],
    # --- Caste, tribe, community -------------------------------------------
    "caste_tribe": [
        r"caste", r"tribe", r"tribal", r"clan", r"got\b", r"gotra",
        r"brahman", r"brahmin", r"rajput", r"thakur", r"rathi", r"rathee",
        r"kanet", r"kanait", r"jat\b", r"jats\b", r"gujar", r"gujjar",
        r"gaddi", r"ghirth", r"girth\b", r"rawat",
        r"chamar", r"chuhra", r"chura\b", r"dagi", r"koli\b", r"kolis\b",
        r"lohar", r"tarkhan", r"julaha", r"jolaha", r"mochi", r"nai\b",
        r"kumhar", r"dumna", r"domna", r"dom\b", r"doms\b", r"sansi",
        r"megh\b", r"meghs\b", r"sepi", r"turi\b", r"bhat\b", r"mirasi",
        r"khatri", r"arora", r"bania", r"mahajan", r"sud\b", r"kayath",
        r"sayyid", r"saiyad", r"sheikh", r"pathan", r"mughal", r"arain",
        r"low[- ]caste", r"high[- ]caste", r"outcast", r"untouchab",
        r"menial castes?", r"depressed", r"pollut", r"impur",
    ],
    # --- Diet, food, intoxicants -------------------------------------------
    "diet_food": [
        r"diet", r"food", r"staple", r"grain", r"wheat", r"barley",
        r"buckwheat", r"phaphra", r"ogla", r"maize", r"millet", r"rice",
        r"pulse", r"dal\b", r"milk", r"ghi\b", r"ghee", r"butter", r"meat",
        r"flesh", r"beef", r"mutton", r"vegetab", r"fruit", r"apple",
        r"potato", r"salt\b", r"sugar", r"gur\b", r"liquor", r"spirit",
        r"drink", r"intoxica", r"opium", r"tobacco", r"hemp", r"bhang",
        r"charas", r"chang\b", r"lugri", r"sur\b", r"famine", r"scarcity",
        r"harvest", r"crop", r"produce\b",
    ],
    # --- Belief, ritual, healing practice (mentalites) --------------------
    "belief_healing": [
        r"deota", r"devta", r"devi\b", r"goddess", r"god\b", r"gods\b",
        r"deity", r"deities", r"shrine", r"temple", r"worship", r"sacrific",
        r"offering", r"spirit", r"ghost", r"demon", r"bhut", r"witch",
        r"evil eye", r"nazar", r"charm", r"amulet", r"spell", r"incantat",
        r"exorc", r"oracle", r"chela", r"gur\b", r"priest", r"faqir",
        r"fakir", r"jogi", r"sadhu", r"superstit", r"omen", r"vow\b",
        r"pilgrim", r"sitla", r"mata\b", r"ritual", r"ceremon", r"rite",
    ],
    # --- Birth, marriage, women, children, sex ratio ----------------------
    "family_birth": [
        r"birth", r"childbirth", r"confinement", r"pregnan", r"infant",
        r"infanticide", r"child", r"children", r"widow", r"marri",
        r"polyandr", r"polygam", r"bride", r"dowry", r"female", r"women",
        r"sex[- ]ratio", r"proportion of the sexes", r"excess of males",
        r"age\b", r"ages\b",
    ],
    # --- State presence: roads, schools, administration ------------------
    "state_infrastructure": [
        r"road", r"bridge", r"railway", r"post[- ]office", r"school",
        r"education", r"literac", r"literate", r"municipal", r"cantonment",
        r"police", r"tahsil", r"district board", r"government",
        r"settlement", r"revenue", r"begar", r"forced labour", r"tax",
    ],
    # --- Place filter: the north-western Himalayan tracts -----------------
    "hill_region": [
        r"kangra", r"kulu", r"kullu", r"lahul", r"lahaul", r"spiti",
        r"simla", r"shimla", r"chamba", r"mandi", r"suket", r"bashahr",
        r"bushahr", r"kotkhai", r"kot khai", r"kotgarh", r"kot ?garh",
        r"nurpur", r"hamirpur", r"palampur", r"dharmsala", r"dharamsala",
        r"kasauli", r"dagshai", r"sabathu", r"subathu", r"sirmur", r"sirmoor",
        r"nahan", r"bilaspur", r"kahlur", r"keonthal", r"jubbal", r"hill states?",
        r"chaupal", r"tandi", r"hazara", r"murree", r"dalhousie",
    ],
}

# Compiled once at import time.
_COMPILED = {
    # trailing \w* captures the whole word, so counts report "insanity", not "insan"
    topic: re.compile(r"\b(?:" + "|".join(stems) + r")[\w-]*", re.IGNORECASE)
    for topic, stems in TOPICS.items()
}


def _fold(text: str) -> str:
    """Strip diacritics so "Kángra"/"Jálandhar" match the plain-ASCII stems."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def tag(text: str) -> dict[str, list[str]]:
    """Return {topic: [matched terms (lower-cased, deduplicated)]}.

    Only topics with at least one hit appear in the result.
    """
    text = _fold(text)
    out: dict[str, list[str]] = {}
    for topic, rx in _COMPILED.items():
        hits = {m.group(0).lower() for m in rx.finditer(text)}
        if hits:
            out[topic] = sorted(hits)
    return out


def topic_terms(text: str) -> list[tuple[str, str]]:
    """Every (topic, term) occurrence, *with* repeats — used for frequency counts."""
    text = _fold(text)
    pairs = []
    for topic, rx in _COMPILED.items():
        pairs.extend((topic, m.group(0).lower()) for m in rx.finditer(text))
    return pairs
