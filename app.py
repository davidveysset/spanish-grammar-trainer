"""Spanish Grammar Trainer — a Streamlit app for practising conjugations.

Two modes:
  • Práctica  — interactive conjugation drills (type-in or multiple choice)
  • Referencia — full conjugation tables for any verb, all tenses

Run with:  streamlit run app.py
"""
from __future__ import annotations

import random

import pandas as pd
import streamlit as st

import verb_data as vd

st.set_page_config(
    page_title="Gramática Española",
    page_icon="🇪🇸",
    layout="centered",
    initial_sidebar_state="expanded",
)


# --------------------------------------------------------------------------
# Cached resources
# --------------------------------------------------------------------------
@st.cache_resource(show_spinner="Cargando el conjugador…")
def _warm_conjugator():
    """Build the shared conjugator once per server process."""
    c = vd.get_conjugator()
    vd.full_conjugation("hablar")  # warm the cache
    return c


_warm_conjugator()


# --------------------------------------------------------------------------
# Session state
# --------------------------------------------------------------------------
def init_state():
    ss = st.session_state
    ss.setdefault("score", 0)
    ss.setdefault("attempts", 0)
    ss.setdefault("streak", 0)
    ss.setdefault("best_streak", 0)
    ss.setdefault("history", [])          # list of dicts, most recent first
    ss.setdefault("question", None)       # current question dict
    ss.setdefault("answered", False)      # has the current question been graded
    ss.setdefault("last_result", None)    # dict describing grading outcome
    ss.setdefault("mc_choice", None)
    ss.setdefault("revealed", False)      # answer shown without grading


init_state()


# --------------------------------------------------------------------------
# Question generation
# --------------------------------------------------------------------------
def _eligible_slots(verbs, tenses, pronoun_raws):
    """Yield candidate (verb, mood, tense, pronoun_raw) tuples that exist."""
    slots = []
    for v in verbs:
        for (mood, tense) in tenses:
            for pr in pronoun_raws:
                slots.append((v, mood, tense, pr))
    random.shuffle(slots)
    return slots


def new_question(cfg):
    """Build a fresh question dict honouring the sidebar configuration."""
    if cfg["format"] == "Tabla completa":
        return _new_table_question(cfg)

    verbs = cfg["verbs"]
    tenses = cfg["tenses"]
    pronoun_raws = [raw for (_lbl, raw)
                    in vd.active_pronouns(include_vosotros=cfg.get("include_vosotros", True))]

    # find a slot that actually exists (imperative has no 'yo', etc.)
    slot = None
    for cand in _eligible_slots(verbs, tenses, pronoun_raws):
        v, mood, tense, pr = cand
        forms = vd.accepted_forms(v, mood, tense, pr)
        if forms:
            slot = (v, mood, tense, pr, forms)
            break
    if slot is None:
        return None

    v, mood, tense, pr, forms = slot
    q = {
        "verb": v,
        "gloss": vd.COMMON_VERBS.get(v, ""),
        "mood": mood,
        "tense": tense,
        "pronoun_raw": pr,
        "pronoun_label": vd.PRONOUN_LABEL.get(pr, pr),
        "answer": forms[0],
        "phrase": vd.full_phrase(v, mood, tense, pr),
        "mode": cfg["format"],
    }
    if cfg["format"] == "Opción múltiple":
        q["options"] = _make_options(q, cfg)
    return q


def _new_table_question(cfg):
    """Build a full-paradigm question: one verb+tense, every person to fill."""
    tenses = list(cfg["tenses"])
    verbs = list(cfg["verbs"])
    random.shuffle(tenses)
    random.shuffle(verbs)

    inc_vos = cfg.get("include_vosotros", True)
    for (mood, tense) in tenses:
        base = vd.IMPERATIVE_PRONOUNS if mood == "imperativo" else vd.PRONOUNS
        pronouns = vd.active_pronouns(base, inc_vos)
        for v in verbs:
            cells = []
            for label, raw in pronouns:
                forms = vd.accepted_forms(v, mood, tense, raw)
                if forms:
                    cells.append({
                        "pronoun_raw": raw,
                        "pronoun_label": label,
                        "answer": forms[0],
                        "all_forms": forms,
                    })
            if len(cells) >= 2:  # a paradigm worth filling
                return {
                    "verb": v,
                    "gloss": vd.COMMON_VERBS.get(v, ""),
                    "mood": mood,
                    "tense": tense,
                    "mode": "Tabla completa",
                    "cells": cells,
                }
    return None


def _make_options(q, cfg):
    """Build 4 distinct multiple-choice options.

    All distractors are OTHER conjugations of the *same verb* — that is much
    more confusable (and useful) than forms of a different verb, which you could
    rule out just by the stem. Priority order:
      1) same tense, other persons   (e.g. tengo / tienes / tiene)
      2) same person, other tenses   (e.g. tengo / tenía / tuve / tendré)
      3) any other slot of the verb  (fallback to guarantee 4 options)
    """
    correct = q["answer"]
    verb = q["verb"]

    def forms_for(mood, tense, pronoun):
        return [f for f in vd.accepted_forms(verb, mood, tense, pronoun)
                if f != correct]

    primary, secondary, tertiary = [], [], []
    pronouns = vd.active_pronouns(include_vosotros=cfg.get("include_vosotros", True))

    for _lbl, pr in pronouns:
        if pr != q["pronoun_raw"]:
            primary += forms_for(q["mood"], q["tense"], pr)

    for (mood, tense, _n, _g) in vd.PRACTICE_TENSES:
        if (mood, tense) != (q["mood"], q["tense"]):
            secondary += forms_for(mood, tense, q["pronoun_raw"])

    for (mood, tense, _n, _g) in vd.PRACTICE_TENSES:
        for _lbl, pr in pronouns:
            tertiary += forms_for(mood, tense, pr)

    distractors = []
    seen = {correct}
    for pool in (primary, secondary, tertiary):
        random.shuffle(pool)
        for f in pool:
            if f not in seen:
                seen.add(f)
                distractors.append(f)
            if len(distractors) >= 3:
                break
        if len(distractors) >= 3:
            break

    opts = [correct] + distractors[:3]
    # pad only in the pathological case of a verb with too few distinct forms
    while len(opts) < 4:
        opts.append(correct + "…")
    random.shuffle(opts)
    return opts


def record_result(q, correct: bool, accent: bool, user_answer: str):
    ss = st.session_state
    ss.attempts += 1
    if correct:
        ss.score += 1
        ss.streak += 1
        ss.best_streak = max(ss.best_streak, ss.streak)
    else:
        ss.streak = 0
    ss.history.insert(0, {
        "Resultado": "✅" if correct else ("≈" if accent else "❌"),
        "Verbo": q["verb"],
        "Tiempo": vd.tense_label(q["mood"], q["tense"]),
        "Pronombre": q["pronoun_label"],
        "Tu respuesta": user_answer or "—",
        "Correcta": q["answer"],
    })
    ss.history = ss.history[:50]


# --------------------------------------------------------------------------
# Sidebar configuration
# --------------------------------------------------------------------------
def sidebar_config():
    st.sidebar.title("🇪🇸 Gramática")
    mode = st.sidebar.radio(
        "Modo", ["Práctica", "Referencia"], key="mode_select"
    )
    st.sidebar.divider()

    cfg = {}
    # Shared setting (applies to both Práctica and Referencia)
    include_vosotros = st.sidebar.checkbox(
        "Incluir «vosotros»",
        value=True,
        key="inc_vos",
        help="Desmárcalo para practicar solo el español latinoamericano "
             "(sin la forma «vosotros» de España).",
    )
    cfg["include_vosotros"] = include_vosotros
    st.sidebar.divider()

    if mode == "Práctica":
        st.sidebar.subheader("Configuración")

        fmt = st.sidebar.radio(
            "Formato",
            ["Escribir la respuesta", "Opción múltiple", "Tabla completa"],
            key="fmt_select",
            help="«Tabla completa»: conjuga las seis personas de un tiempo a la vez.",
        )
        cfg["format"] = fmt

        # --- tense selection, grouped by mood ---
        st.sidebar.markdown("**Tiempos verbales**")
        groups = vd.tenses_grouped()
        default_group = "Indicativo · simples"
        selected_tenses = []
        for grp, keys in groups.items():
            with st.sidebar.expander(grp, expanded=(grp == default_group)):
                for (mood, tense) in keys:
                    label = vd.TENSE_DISPLAY[(mood, tense)]
                    checked = st.checkbox(
                        label,
                        value=(grp == default_group),
                        key=f"t_{mood}_{tense}",
                    )
                    if checked:
                        selected_tenses.append((mood, tense))
        cfg["tenses"] = selected_tenses

        # --- verb pool ---
        st.sidebar.markdown("**Verbos**")
        all_verbs = list(vd.COMMON_VERBS.keys())
        use_subset = st.sidebar.checkbox(
            "Elegir verbos específicos", value=False, key="verb_subset"
        )
        if use_subset:
            chosen = st.sidebar.multiselect(
                "Verbos a practicar",
                options=all_verbs,
                default=all_verbs[:12],
                format_func=lambda v: f"{v} — {vd.COMMON_VERBS[v]}",
                key="verb_pick",
            )
            cfg["verbs"] = chosen or all_verbs
        else:
            cfg["verbs"] = all_verbs

    return mode, cfg


# --------------------------------------------------------------------------
# Práctica view
# --------------------------------------------------------------------------
def render_scoreboard():
    ss = st.session_state
    acc = (ss.score / ss.attempts * 100) if ss.attempts else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Aciertos", f"{ss.score}/{ss.attempts}")
    c2.metric("Precisión", f"{acc:.0f}%")
    c3.metric("Racha", ss.streak)
    c4.metric("Mejor racha", ss.best_streak)


def practice_view(cfg):
    ss = st.session_state
    st.title("Práctica de conjugación")

    if not cfg["tenses"]:
        st.warning("Selecciona al menos un tiempo verbal en la barra lateral. ⬅️")
        return

    render_scoreboard()
    st.divider()

    # regenerate if the format was switched under a stale question
    if ss.question is not None and ss.question.get("mode") != cfg["format"]:
        _next_question()

    # generate a question if needed
    if ss.question is None:
        ss.question = new_question(cfg)
        ss.answered = False
        ss.last_result = None
        ss.mc_choice = None
        if ss.question is None:
            st.error("No hay combinaciones válidas con esta configuración.")
            return

    q = ss.question

    # --- prompt card ---
    subtitle = (
        "<i>Conjuga todas las personas</i> &nbsp;·&nbsp; <i>{}</i>".format(q["gloss"])
        if q["mode"] == "Tabla completa"
        else "<b>{}</b> &nbsp;·&nbsp; <i>{}</i>".format(q["pronoun_label"], q["gloss"])
    )
    st.markdown(
        f"""
        <div style="background:rgba(120,120,160,0.10);border-radius:14px;
                    padding:18px 22px;margin-bottom:10px;">
          <div style="font-size:0.85rem;opacity:0.7;letter-spacing:0.5px;">
            {vd.tense_label(q['mood'], q['tense']).upper()}
          </div>
          <div style="font-size:2.0rem;font-weight:700;margin:2px 0;">
            {q['verb']}
          </div>
          <div style="font-size:1.1rem;opacity:0.85;">
            {subtitle}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if q["mode"] == "Tabla completa":
        _practice_table(q)
    elif q["mode"] == "Escribir la respuesta":
        _practice_typed(q)          # self-contained: feedback + Enter-to-advance
    else:
        _practice_mc(q)
        _mc_feedback(q)

    _recent_history()


def _feedback_text(q):
    """Render the correct/accent/wrong feedback for a graded single answer."""
    ss = st.session_state
    if ss.revealed and not ss.answered:
        st.info(f"👁️ Respuesta: **{q['answer']}**  ·  {q['phrase']}")
        return
    if ss.answered and ss.last_result:
        r = ss.last_result
        if r["status"] == "correct":
            st.success(f"¡Correcto!  **{q['phrase']}**")
        elif r["status"] == "accent":
            st.warning(
                f"Casi — revisa los acentos. La forma correcta es **{q['answer']}** "
                f"(tú escribiste “{r['user']}”)."
            )
        else:
            st.error(f"Incorrecto. La respuesta correcta es **{q['answer']}**  ·  {q['phrase']}")
        if len(r["all_forms"]) > 1:
            st.caption("También válido: " + ", ".join(r["all_forms"][1:]))


def _mc_feedback(q):
    """Feedback + click-to-advance button for multiple-choice mode."""
    ss = st.session_state
    if ss.answered or ss.revealed:
        _feedback_text(q)
        st.button("Siguiente ➡️", on_click=_next_question, type="primary", width="stretch")


def _grade(q, user_answer):
    ss = st.session_state
    status, forms = vd.check_answer(
        user_answer, q["verb"], q["mood"], q["tense"], q["pronoun_raw"]
    )
    correct = status == "correct"
    accent = status == "accent"
    ss.answered = True
    ss.last_result = {
        "status": status,
        "user": user_answer,
        "all_forms": forms,
    }
    # accent counts as correct for scoring (letters right) but flagged
    record_result(q, correct or accent, accent and not correct, user_answer)


def _practice_typed(q):
    ss = st.session_state
    locked = ss.answered or ss.revealed

    # feedback goes above the form so it reads before the "Siguiente" control
    if locked:
        _feedback_text(q)

    with st.form(key="typed_form", clear_on_submit=True):
        answer = st.text_input(
            "Escribe la conjugación:",
            key="typed_answer",
            placeholder=("Pulsa Enter para la siguiente →" if locked else "tu respuesta…"),
            label_visibility="collapsed",
        )
        if locked:
            # the box keeps focus after grading, so Enter submits this button
            advance = st.form_submit_button(
                "Siguiente ➡️", type="primary", width="stretch"
            )
            submitted = reveal = False
        else:
            c1, c2 = st.columns([3, 1])
            submitted = c1.form_submit_button("Comprobar", type="primary", width="stretch")
            reveal = c2.form_submit_button(
                "👁️ Ver", width="stretch",
                help="Mostrar la respuesta (no cuenta para la puntuación).",
            )
            advance = False

    if submitted:
        _grade(q, answer)
        st.rerun()
    if reveal:
        ss.revealed = True
        st.rerun()
    if advance:
        _next_question()
        st.rerun()


def _practice_mc(q):
    ss = st.session_state
    st.write("Elige la forma correcta:")
    show_answer = ss.answered or ss.revealed
    cols = st.columns(2)
    for i, opt in enumerate(q["options"]):
        col = cols[i % 2]
        # highlight the correct/chosen option once graded or revealed
        label = opt
        if show_answer:
            if opt == q["answer"]:
                label = f"✅ {opt}"
            elif opt == ss.mc_choice:
                label = f"❌ {opt}"
        if col.button(label, key=f"mc_{i}", disabled=show_answer, width="stretch"):
            ss.mc_choice = opt
            _grade(q, opt)
            st.rerun()
    if not show_answer:
        if st.button("👁️ Ver respuesta", key="mc_reveal", width="stretch",
                     help="Mostrar la respuesta (no cuenta para la puntuación)."):
            ss.revealed = True
            st.rerun()


def _practice_table(q):
    """Fill-the-whole-paradigm mode: one input per person, graded together."""
    ss = st.session_state
    cells = q["cells"]

    if not ss.answered and not ss.revealed:
        with st.form(key="table_form", clear_on_submit=True):
            typed = {}
            for cell in cells:
                typed[cell["pronoun_raw"]] = st.text_input(
                    cell["pronoun_label"],
                    key=f"tbl_{cell['pronoun_raw']}",
                    placeholder="…",
                )
            c1, c2 = st.columns([3, 1])
            submitted = c1.form_submit_button(
                "Comprobar tabla", type="primary", width="stretch"
            )
            reveal = c2.form_submit_button(
                "👁️ Ver", width="stretch",
                help="Mostrar la tabla completa (no cuenta para la puntuación).",
            )
        if submitted:
            _grade_table(q, typed)
            st.rerun()
        if reveal:
            ss.revealed = True
            st.rerun()
        return

    # --- revealed: show the full answer key, no scoring ---
    if ss.revealed and not ss.answered:
        rows = [{"Pronombre": c["pronoun_label"], "Correcta": c["answer"]} for c in cells]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.info("👁️ Respuestas reveladas (no cuenta para la puntuación).")
        st.button("Siguiente ➡️", on_click=_next_question, type="primary", width="stretch")
        return

    # --- answered: show per-cell results ---
    r = ss.last_result
    rows = []
    for cell in cells:
        res = r["cells"][cell["pronoun_raw"]]
        icon = {"correct": "✅", "accent": "≈", "wrong": "❌"}[res["status"]]
        rows.append({
            "": icon,
            "Pronombre": cell["pronoun_label"],
            "Tu respuesta": res["user"] or "—",
            "Correcta": cell["answer"],
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    n_right = r["n_right"]
    total = len(cells)
    if n_right == total:
        st.success(f"¡Tabla perfecta! {n_right}/{total} ✅")
    elif r["n_accent"] and n_right + 0 == total:
        st.warning(f"Todo bien salvo acentos — {n_right}/{total}.")
    else:
        st.error(f"{n_right}/{total} correctas. Revisa las marcadas con ❌.")

    st.button("Siguiente ➡️", on_click=_next_question, type="primary", width="stretch")


def _grade_table(q, typed):
    """Grade every cell of a full-paradigm answer and update the scoreboard."""
    ss = st.session_state
    cells = q["cells"]
    results = {}
    n_right = n_accent = 0
    for cell in cells:
        pr = cell["pronoun_raw"]
        status, _forms = vd.check_answer(
            typed.get(pr, ""), q["verb"], q["mood"], q["tense"], pr
        )
        results[pr] = {"status": status, "user": typed.get(pr, "")}
        if status in ("correct", "accent"):
            n_right += 1
        if status == "accent":
            n_accent += 1

    total = len(cells)
    ss.answered = True
    ss.last_result = {"cells": results, "n_right": n_right, "n_accent": n_accent}

    # scoreboard: each form is one attempt; the table is one unit for the streak
    ss.score += n_right
    ss.attempts += total
    if n_right == total:
        ss.streak += 1
        ss.best_streak = max(ss.best_streak, ss.streak)
    else:
        ss.streak = 0

    icon = "✅" if n_right == total else f"{n_right}/{total}"
    ss.history.insert(0, {
        "Resultado": icon,
        "Verbo": q["verb"],
        "Tiempo": vd.tense_label(q["mood"], q["tense"]),
        "Pronombre": "(tabla completa)",
        "Tu respuesta": "—",
        "Correcta": "—",
    })
    ss.history = ss.history[:50]


def _next_question():
    ss = st.session_state
    # clear table input widgets from the previous question, if any
    for cell in (ss.question or {}).get("cells", []):
        ss.pop(f"tbl_{cell['pronoun_raw']}", None)
    ss.question = None
    ss.answered = False
    ss.last_result = None
    ss.mc_choice = None
    ss.revealed = False
    # clear typed answer widget
    if "typed_answer" in ss:
        del ss["typed_answer"]


def _recent_history():
    ss = st.session_state
    if ss.history:
        st.divider()
        with st.expander(f"Historial reciente ({len(ss.history)})", expanded=False):
            st.dataframe(
                pd.DataFrame(ss.history),
                hide_index=True,
                width="stretch",
            )
            if st.button("Reiniciar puntuación"):
                for k in ("score", "attempts", "streak", "best_streak", "history"):
                    ss[k] = 0 if k != "history" else []
                st.rerun()


# --------------------------------------------------------------------------
# Referencia view
# --------------------------------------------------------------------------
def reference_view():
    st.title("Tablas de conjugación")
    st.caption("Consulta cualquier verbo con todos sus tiempos.")

    common = list(vd.COMMON_VERBS.keys())
    col1, col2 = st.columns([2, 1])
    with col1:
        typed = st.text_input(
            "Escribe un verbo (infinitivo)", placeholder="p. ej. tener, gustar, correr…"
        )
    with col2:
        picked = st.selectbox("…o elige uno común", ["—"] + sorted(common))

    verb = typed.strip().lower() or (picked if picked != "—" else "")
    if not verb:
        st.info("Escribe o elige un verbo para ver sus tablas.")
        return

    data = vd.full_conjugation(verb)
    if not data:
        st.error(f"No se encontró el verbo “{verb}”. Comprueba la ortografía del infinitivo.")
        return

    gloss = vd.COMMON_VERBS.get(verb)
    header = f"### {verb}"
    if gloss:
        header += f"  ·  _{gloss}_"
    st.markdown(header)

    # non-finite forms
    nonfinite = []
    for mood, tenses in data["moods"].items():
        if mood in ("infinitivo", "gerundio", "participo"):
            for _t, rows in tenses.items():
                if rows:
                    nonfinite.append(rows[0]["c"][0])
    if nonfinite:
        st.caption("Formas no personales:  " + "  ·  ".join(nonfinite))

    # render finite tenses grouped by our metadata order, in tabs per mood group
    groups = vd.tenses_grouped()
    tab_labels = list(groups.keys())
    tabs = st.tabs([lbl.split(" · ")[0] + (" · " + lbl.split(" · ")[1] if " · " in lbl else "")
                    for lbl in tab_labels])
    for tab, grp in zip(tabs, tab_labels):
        with tab:
            for (mood, tense) in groups[grp]:
                rows = data["moods"].get(mood, {}).get(tense)
                if not rows:
                    continue
                st.markdown(f"**{vd.TENSE_DISPLAY[(mood, tense)]}**")
                table = _tense_table(rows, mood)
                st.dataframe(table, hide_index=True, width="stretch")


def _tense_table(rows, mood):
    """Build a tidy 2-column (pronombre, forma) DataFrame for one tense."""
    base = vd.IMPERATIVE_PRONOUNS if mood == "imperativo" else vd.PRONOUNS
    pronouns = vd.active_pronouns(base, st.session_state.get("inc_vos", True))
    data = []
    for label, raw in pronouns:
        form = ""
        for entry in rows:
            if entry.get("pr") == raw:
                form = entry["c"][0]
                break
        data.append({"Pronombre": label, "Conjugación": form})
    return pd.DataFrame(data)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    mode, cfg = sidebar_config()
    if mode == "Práctica":
        practice_view(cfg)
    else:
        reference_view()

    st.sidebar.divider()
    st.sidebar.caption(
        "Datos de conjugación: biblioteca offline **verbecc**.\n\n"
        f"{len(vd.COMMON_VERBS)} verbos comunes · {len(vd.PRACTICE_TENSES)} tiempos."
    )


if __name__ == "__main__":
    main()
