"""Dictionary spell check that points the AI review at likely misspellings.

The AI proofreader receives these words as hints, so ordinary typos are not
missed in long tables. Only an unambiguous lowercase misspelling is corrected
without the AI; everything else stays a hint or a note for the user to check.
"""
import re
from difflib import SequenceMatcher
from functools import lru_cache

from services.quotation_polish import _PROTECTED_TEXT

# Water-treatment and commercial words missing from a general dictionary.
TRADE_WORDS = {
    'aerobic', 'anaerobic', 'anoxic', 'antiscalant', 'antiscalants', 'backwash', 'backwashing',
    'biomedia', 'bioreactor', 'chlorinator', 'clarifier', 'clarifiers', 'coagulant', 'coagulants',
    'dechlorination', 'decanter', 'degasser', 'demineralisation', 'demineralization', 'diffuser',
    'diffusers', 'electrochlorinator', 'electrochlorination', 'filtrate', 'flocculant', 'flocculants',
    'flocculator', 'hypochlorite', 'lamella', 'manifold', 'metabisulphite', 'metabisulfite',
    'multiport', 'nanofiltration', 'ozonation', 'ozonator', 'permeate', 'polyelectrolyte',
    'polymeric', 'polypropylene', 'prefab', 'prefabricated', 'precommissioning', 'rotameter',
    'rotameters', 'settler', 'settlers', 'skid', 'skids', 'softener', 'softeners', 'submersible',
    'tubesettler', 'ultrafiltration', 'underdrain', 'uncoated', 'unskilled', 'weir', 'weirs',
    'dosing', 'sulphate', 'sulphuric', 'polyelectrolytes', 'hydropneumatic', 'mbbr', 'frp',
    'hdpe', 'upvc', 'cpvc', 'msrl', 'msep', 'ssrl', 'kld', 'mld', 'lph', 'nos', 'nrv', 'mcc',
    'plc', 'scada', 'tds', 'tss', 'bod', 'cod', 'stp', 'etp', 'wtp', 'zld', 'mee', 'atfd',
    'cartridge', 'cartridges', 'galvanised', 'galvanized', 'recirculation', 'sludge', 'centrifugal',
    'turbidity', 'oxidation', 'chlorination', 'disinfection', 'neutralisation', 'neutralization',
    'purchaser', 'purchaser’s', 'subcontractors', 'majeure', 'warehousing', 'consignee', 'gst',
    'contactor', 'contactors', 'wastewater', 'approx', 'scalant', 'instrumentations', 'nipple',
    'tubewell', 'borewell', 'pretreatment', 'posttreatment', 'mtr', 'mtrs', 'hrs', 'qty',
}
# Common makes in water-treatment quotations, so a misspelt brand gets a suggestion.
BRANDS = {
    'crompton', 'kirloskar', 'lubi', 'grundfos', 'astral', 'schneider', 'shimge', 'zoloto',
    'starlite', 'verito', 'havells', 'siemens', 'polycab', 'finolex', 'supreme', 'honeywell',
    'danfoss', 'kabel', 'akash', 'vasu', 'hydranautics', 'filmtec', 'toray', 'pentair',
    'cherry', 'minimax',
}
TRADE_WORDS |= BRANDS | {'rotameter', 'flowmeter', 'monoblock'}

# British spellings the American dictionary does not hold: (British ending, American ending).
_BRITISH = (
    ('isation', 'ization'), ('isations', 'izations'), ('ise', 'ize'), ('ised', 'ized'),
    ('ises', 'izes'), ('ising', 'izing'), ('yse', 'yze'), ('ysed', 'yzed'), ('our', 'or'),
    ('ours', 'ors'), ('oured', 'ored'), ('ouring', 'oring'), ('tre', 'ter'), ('tres', 'ters'),
    ('bre', 'ber'), ('bres', 'bers'), ('lled', 'led'), ('lling', 'ling'), ('ller', 'ler'),
    ('ogue', 'og'), ('ence', 'ense'), ('mme', 'm'), ('mmes', 'ms'), ('ae', 'e'),
)

# Words between "/" are alternatives ("cromptom/ABB"); URLs and paths are masked first.
_WORD = re.compile(r"(?<![\w@.\\])([A-Za-z][a-z]{3,})(?![\w@\\]|\.\w)")


@lru_cache(maxsize=1)
def _checker():
    try:
        from spellchecker import SpellChecker
    except ImportError:  # The AI review still runs without the dictionary.
        return None
    checker = SpellChecker(distance=2)
    checker.word_frequency.load_words(TRADE_WORDS)
    return checker


def _known(checker, word):
    if word in TRADE_WORDS or word in checker:
        return True
    for british, american in _BRITISH:
        if word.endswith(british) and word[:-len(british)] + american in checker:
            return True
    return False


def _candidates(checker, word):
    near = checker.edit_distance_1(word) & set(checker.word_frequency.dictionary)
    far = set()
    if not near:
        far = checker.candidates(word) or set()
        far.discard(word)
    frequency = checker.word_frequency.dictionary
    # Closest spelling first (reqirement → requirement, not retirement), then the commoner word.
    rank = lambda value: (-round(SequenceMatcher(None, word, value).ratio(), 3), -frequency.get(value, 0))
    return sorted(near, key=rank), sorted(far, key=rank)


def suspects(text):
    """Return {word: [suggestions]} for words a dictionary does not know.

    Names, models, brands, codes, URLs and capitalised short words are left alone.
    """
    checker = _checker()
    if checker is None:
        return {}
    masked = _PROTECTED_TEXT.sub(lambda match: ' ' * len(match.group()), str(text))
    result = {}
    for match in _WORD.finditer(masked):
        word = match.group(1)
        lower = word.casefold()
        if word in result or _known(checker, lower):
            continue
        near, far = _candidates(checker, lower)
        # A capitalised word without a common near word is usually a name or brand.
        frequency = checker.word_frequency.dictionary
        if word[0].isupper() and (len(word) < 6 or not near or frequency.get(near[0], 0) < 100):
            continue
        suggestions = (near or far)[:3]
        if not suggestions:
            continue
        if word[0].isupper():
            suggestions = [s[:1].upper() + s[1:] for s in suggestions]
        result[word] = suggestions
    return result


def safe_corrections(text):
    """Correct only lowercase words with a single, clear dictionary match."""
    checker = _checker()
    if checker is None:
        return text
    fixes = {}
    for word in suspects(text):
        if not word.islower() or len(word) < 5 or re.search(r'[-‐]' + re.escape(word) + r'|' + re.escape(word) + r'[-‐]', text):
            continue
        near, _ = _candidates(checker, word)
        frequency = checker.word_frequency.dictionary
        best = sorted(near, key=lambda value: -frequency[value])
        if len(near) == 1 or (len(near) > 1 and near[0] == best[0] and frequency[best[0]] >= 20 * frequency[best[1]]):
            fixes[word] = near[0].capitalize() if near[0] in BRANDS else near[0]
    if not fixes:
        return text
    pattern = re.compile(r'(?<![\w@.\\])(' + '|'.join(map(re.escape, fixes)) + r')(?![\w@\\]|\.\w)')
    parts, offset = [], 0
    for protected in _PROTECTED_TEXT.finditer(text):
        parts.extend((pattern.sub(lambda m: fixes[m.group()], text[offset:protected.start()]), protected.group()))
        offset = protected.end()
    parts.append(pattern.sub(lambda m: fixes[m.group()], text[offset:]))
    return ''.join(parts)
