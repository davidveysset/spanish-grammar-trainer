"""Verb pool, tense metadata, and conjugation helpers built on verbecc.

All Spanish conjugation data comes from the offline `verbecc` library
(dictionary of ~9,700 verbs). This module exposes:

  - COMMON_VERBS : curated list of frequent verbs (infinitive -> English gloss)
  - PRACTICE_TENSES : the finite mood/tense slots eligible for exercises
  - PRONOUNS : the canonical six-person paradigm
  - helper functions to pull a single form or a full table
"""
from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from verbecc import CompleteConjugator

# --------------------------------------------------------------------------
# Disable verbecc's ML template prediction.
#
# Every verb this app uses lives in verbecc's dictionary, so ML prediction is
# never needed. Turning it off (a) makes startup instant instead of triggering
# a ~75s scikit-learn training run on machines with no cached model, and
# (b) makes unknown verbs raise a clean VerbNotFoundError instead of returning
# a low-confidence (often wrong) guess. We flip the module-level `config` flag
# *before* the conjugator is built, so it works regardless of the value shipped
# in verbecc's yaml — i.e. it survives a fresh `pip install`.
# --------------------------------------------------------------------------
try:  # pragma: no cover - defensive against verbecc internal restructuring
    from verbecc.src.defs.types.data import verbs as _verbs_mod
    _verbs_mod.config.ENABLE_ML_PREDICTION = False
except Exception:
    pass


# --------------------------------------------------------------------------
# Conjugator (single shared instance)
# --------------------------------------------------------------------------
_CONJUGATOR: Optional[CompleteConjugator] = None


def get_conjugator() -> CompleteConjugator:
    global _CONJUGATOR
    if _CONJUGATOR is None:
        _CONJUGATOR = CompleteConjugator(lang="es")
    return _CONJUGATOR


# --------------------------------------------------------------------------
# A few very common verbs point at *defective* templates in verbecc's bundled
# data (empty endings for most persons), which makes verbecc raise or emit
# blanks. They are perfectly regular -ar verbs, so we conjugate them by taking
# a known-good regular -ar model ("hablar") and swapping in the target stem.
# --------------------------------------------------------------------------
_MODEL_AR_INFINITIVE = "hablar"
_MODEL_AR_STEM = "habl"
_DEFECTIVE_REGULAR_AR = {"pasar", "resultar"}


# --------------------------------------------------------------------------
# Canonical six-person paradigm.
# verbecc returns extra rows (vos, ella, usted, ellas, ustedes); we key on the
# pronoun string it uses for the "textbook" row of each (person, number) slot.
# --------------------------------------------------------------------------
# label shown to the learner  ->  pronoun string as it appears in verbecc data
PRONOUNS: List[Tuple[str, str]] = [
    ("yo", "yo"),
    ("tú", "tú"),
    ("él / ella / usted", "él"),
    ("nosotros", "nosotros"),
    ("vosotros", "vosotros"),
    ("ellos / ellas / ustedes", "ellos"),
]
# pronoun-string -> display label
PRONOUN_LABEL: Dict[str, str] = {raw: label for label, raw in PRONOUNS}

# Imperative has no "yo" form.
IMPERATIVE_PRONOUNS: List[Tuple[str, str]] = [
    p for p in PRONOUNS if p[1] != "yo"
]


def active_pronouns(pronouns=None, include_vosotros: bool = True):
    """Return the pronoun list, optionally dropping the España-only 'vosotros'.

    Latin-American Spanish uses 'ustedes' for the 2nd-person plural instead of
    'vosotros', so learners focused on that variety can switch 'vosotros' off.
    """
    pronouns = PRONOUNS if pronouns is None else pronouns
    if include_vosotros:
        return list(pronouns)
    return [p for p in pronouns if p[1] != "vosotros"]


# --------------------------------------------------------------------------
# Tense metadata.
# Each entry: (mood, tense, spanish_display_name, group_label)
# `mood`/`tense` are the exact keys verbecc uses.
# --------------------------------------------------------------------------
TenseKey = Tuple[str, str]

PRACTICE_TENSES: List[Tuple[str, str, str, str]] = [
    # --- Indicativo: simple ---
    ("indicativo", "presente", "Presente", "Indicativo · simples"),
    ("indicativo", "pretérito-perfecto-simple", "Pretérito perfecto simple (indefinido)", "Indicativo · simples"),
    ("indicativo", "pretérito-imperfecto", "Pretérito imperfecto", "Indicativo · simples"),
    ("indicativo", "futuro", "Futuro simple", "Indicativo · simples"),
    # --- Indicativo: compuestos ---
    ("indicativo", "pretérito-perfecto-compuesto", "Pretérito perfecto compuesto", "Indicativo · compuestos"),
    ("indicativo", "pretérito-pluscuamperfecto", "Pretérito pluscuamperfecto", "Indicativo · compuestos"),
    ("indicativo", "pretérito-anterior", "Pretérito anterior", "Indicativo · compuestos"),
    ("indicativo", "futuro-perfecto", "Futuro perfecto", "Indicativo · compuestos"),
    # --- Condicional ---
    ("condicional", "presente", "Condicional simple", "Condicional"),
    ("condicional", "perfecto", "Condicional perfecto", "Condicional"),
    # --- Subjuntivo ---
    ("subjuntivo", "presente", "Presente", "Subjuntivo"),
    ("subjuntivo", "pretérito-imperfecto-1", "Pretérito imperfecto (-ra)", "Subjuntivo"),
    ("subjuntivo", "pretérito-imperfecto-2", "Pretérito imperfecto (-se)", "Subjuntivo"),
    ("subjuntivo", "futuro", "Futuro simple", "Subjuntivo"),
    ("subjuntivo", "pretérito-perfecto", "Pretérito perfecto", "Subjuntivo"),
    ("subjuntivo", "pretérito-pluscuamperfecto-1", "Pretérito pluscuamperfecto (-ra)", "Subjuntivo"),
    ("subjuntivo", "pretérito-pluscuamperfecto-2", "Pretérito pluscuamperfecto (-se)", "Subjuntivo"),
    ("subjuntivo", "futuro-perfecto", "Futuro perfecto", "Subjuntivo"),
    # --- Imperativo ---
    ("imperativo", "afirmativo", "Imperativo afirmativo", "Imperativo"),
    ("imperativo", "negativo", "Imperativo negativo", "Imperativo"),
]

# quick lookups
TENSE_DISPLAY: Dict[TenseKey, str] = {
    (m, t): name for (m, t, name, _grp) in PRACTICE_TENSES
}
TENSE_GROUP: Dict[TenseKey, str] = {
    (m, t): grp for (m, t, _name, grp) in PRACTICE_TENSES
}


def tense_label(mood: str, tense: str) -> str:
    """Human label including the mood, e.g. 'Indicativo · Presente'."""
    grp = TENSE_GROUP.get((mood, tense), mood.capitalize())
    name = TENSE_DISPLAY.get((mood, tense), tense)
    mood_part = grp.split(" · ")[0]
    return f"{mood_part} · {name}"


def tenses_grouped() -> Dict[str, List[TenseKey]]:
    """Ordered mapping of group label -> [ (mood,tense), ... ]."""
    out: Dict[str, List[TenseKey]] = {}
    for (m, t, _name, grp) in PRACTICE_TENSES:
        out.setdefault(grp, []).append((m, t))
    return out


# --------------------------------------------------------------------------
# Curated common verbs (infinitive -> English gloss).
# Emphasis on high-frequency verbs and the core irregulars.
# --------------------------------------------------------------------------
COMMON_VERBS: Dict[str, str] = {
    "ser": "to be (essence)",
    "estar": "to be (state)",
    "haber": "to have (auxiliary)",
    "tener": "to have",
    "hacer": "to do / make",
    "ir": "to go",
    "venir": "to come",
    "decir": "to say / tell",
    "poder": "to be able to / can",
    "querer": "to want / love",
    "saber": "to know (facts)",
    "conocer": "to know (people/places)",
    "poner": "to put / place",
    "salir": "to leave / go out",
    "dar": "to give",
    "ver": "to see",
    "llegar": "to arrive",
    "pasar": "to pass / happen",
    "deber": "must / ought to",
    "parecer": "to seem",
    "quedar": "to stay / remain",
    "creer": "to believe",
    "hablar": "to speak / talk",
    "llevar": "to carry / wear",
    "dejar": "to leave / let",
    "seguir": "to follow / continue",
    "encontrar": "to find",
    "llamar": "to call",
    "pensar": "to think",
    "volver": "to return / come back",
    "empezar": "to begin",
    "comenzar": "to start",
    "entender": "to understand",
    "pedir": "to ask for / request",
    "recordar": "to remember",
    "terminar": "to finish",
    "permitir": "to allow",
    "aparecer": "to appear",
    "conseguir": "to get / obtain",
    "esperar": "to wait / hope",
    "buscar": "to look for",
    "existir": "to exist",
    "entrar": "to enter",
    "trabajar": "to work",
    "escribir": "to write",
    "perder": "to lose",
    "producir": "to produce",
    "ocurrir": "to occur",
    "recibir": "to receive",
    "necesitar": "to need",
    "mantener": "to maintain / keep",
    "resultar": "to turn out",
    "leer": "to read",
    "caer": "to fall",
    "cambiar": "to change",
    "presentar": "to present / introduce",
    "crear": "to create",
    "abrir": "to open",
    "considerar": "to consider",
    "oír": "to hear",
    "acabar": "to finish / just done",
    "convertir": "to convert / become",
    "ganar": "to win / earn",
    "formar": "to form",
    "traer": "to bring",
    "partir": "to leave / split",
    "morir": "to die",
    "aceptar": "to accept",
    "realizar": "to carry out",
    "suponer": "to suppose",
    "comprender": "to understand",
    "lograr": "to achieve",
    "explicar": "to explain",
    "preguntar": "to ask (a question)",
    "tocar": "to touch / play (instrument)",
    "reconocer": "to recognize",
    "estudiar": "to study",
    "alcanzar": "to reach",
    "nacer": "to be born",
    "dirigir": "to direct / manage",
    "correr": "to run",
    "comer": "to eat",
    "beber": "to drink",
    "vivir": "to live",
    "comprar": "to buy",
    "vender": "to sell",
    "usar": "to use",
    "jugar": "to play (games)",
    "dormir": "to sleep",
    "sentir": "to feel",
    "servir": "to serve",
    "contar": "to count / tell",
    "mostrar": "to show",
    "mover": "to move",
    "elegir": "to choose",
    "cerrar": "to close",
    "andar": "to walk",
    "caber": "to fit",
    "valer": "to be worth",
    "construir": "to build",
    "destruir": "to destroy",
    "huir": "to flee",
    "reír": "to laugh",
    "coger": "to take / grab",
    "enviar": "to send",
    "actuar": "to act",
    "viajar": "to travel",
    "ayudar": "to help",
    "gustar": "to be pleasing (to like)",
    "levantarse": "to get up",
    "acostarse": "to go to bed",
    "ducharse": "to shower",
    "vestirse": "to get dressed",
    "sentarse": "to sit down",
    "casarse": "to get married",
}


# --------------------------------------------------------------------------
# Text normalization / answer checking
# --------------------------------------------------------------------------
def strip_accents(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )


def _normalize(s: str) -> str:
    return " ".join(s.strip().lower().split())


# --------------------------------------------------------------------------
# Core conjugation access
# --------------------------------------------------------------------------
@lru_cache(maxsize=512)
def _conjugate_json(infinitive: str) -> str:
    """Return the raw verbecc JSON for a verb (cached).

    For the handful of common verbs verbecc ships a broken template for, we
    substitute the stem into a regular -ar model verb's conjugation.
    """
    if infinitive in _DEFECTIVE_REGULAR_AR:
        stem = infinitive[:-2]  # drop the 'ar'
        model = get_conjugator().conjugate(_MODEL_AR_INFINITIVE).to_json()
        return model.replace(_MODEL_AR_STEM, stem)
    return get_conjugator().conjugate(infinitive).to_json()


@lru_cache(maxsize=512)
def full_conjugation(infinitive: str) -> Optional[dict]:
    """Full moods/tenses dict for a verb, or None if not found.

    Cached: callers (e.g. multiple-choice distractor generation) hit the same
    verb hundreds of times per question, so we parse the JSON only once. The
    returned dict is treated as read-only by callers.
    """
    try:
        return json.loads(_conjugate_json(infinitive))
    except Exception:
        return None


def _row_form(entry: dict) -> str:
    """Bare conjugated form for one paradigm row.

    verbecc rows look like {'c': ['yo tengo'], 'pr': 'yo', ...} — we drop the
    leading pronoun so the learner types just 'tengo'. Imperative negative rows
    look like {'c': ['no tengas'], 'pr': 'tú'} — we keep the 'no'.
    """
    text = entry["c"][0]
    pr = entry.get("pr")
    if pr and text.startswith(pr + " "):
        return text[len(pr) + 1:]
    return text


def accepted_forms(infinitive: str, mood: str, tense: str, pronoun: str) -> List[str]:
    """All acceptable bare answers for a (verb, mood, tense, pronoun) slot.

    Returns [] if the slot does not exist (e.g. imperative 'yo').
    """
    data = full_conjugation(infinitive)
    if not data:
        return []
    rows = data.get("moods", {}).get(mood, {}).get(tense)
    if not rows:
        return []
    forms: List[str] = []
    for entry in rows:
        if entry.get("pr") == pronoun:
            for variant in entry["c"]:
                pr = entry.get("pr")
                form = variant[len(pr) + 1:] if pr and variant.startswith(pr + " ") else variant
                if form not in forms:
                    forms.append(form)
    return forms


def full_phrase(infinitive: str, mood: str, tense: str, pronoun: str) -> str:
    """The canonical answer WITH pronoun, for display (e.g. 'yo tengo')."""
    data = full_conjugation(infinitive)
    if data:
        rows = data.get("moods", {}).get(mood, {}).get(tense, [])
        for entry in rows:
            if entry.get("pr") == pronoun:
                return entry["c"][0]
    return ""


def check_answer(user: str, infinitive: str, mood: str, tense: str, pronoun: str):
    """Grade a typed answer.

    Returns (status, accepted_forms) where status is one of:
      'correct'      exact match (accents included)
      'accent'       right letters, wrong/missing accents
      'wrong'        incorrect
    A leading pronoun the learner typed is tolerated.
    """
    forms = accepted_forms(infinitive, mood, tense, pronoun)
    if not forms:
        return "wrong", forms

    u = _normalize(user)
    # tolerate a leading pronoun the learner may have typed
    for label, raw in PRONOUNS:
        if u.startswith(raw + " "):
            u = u[len(raw) + 1:]
            break

    norm_forms = [_normalize(f) for f in forms]
    if u in norm_forms:
        return "correct", forms
    if strip_accents(u) in [strip_accents(f) for f in norm_forms]:
        return "accent", forms
    return "wrong", forms


def slot_exists(infinitive: str, mood: str, tense: str, pronoun: str) -> bool:
    return len(accepted_forms(infinitive, mood, tense, pronoun)) > 0
