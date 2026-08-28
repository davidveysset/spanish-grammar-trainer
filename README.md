# 🇪🇸 Gramática Española — Spanish Conjugation Trainer

An interactive Streamlit app to practise Spanish verb grammar — conjugations
across every mood and tense — plus a reference section to look up full
conjugation tables for any verb.

All conjugation data comes from the **offline** [`verbecc`](https://pypi.org/project/verbecc/)
library, so the app works with no internet connection and no API keys.

## Features

### 📝 Práctica (practice)
- Three formats:
  - **Escribir la respuesta** — type the single conjugated form.
  - **Opción múltiple** — pick the right form from four options.
  - **Tabla completa** — fill *all* persons of a verb+tense at once; each cell is
    graded individually and the whole table counts as one streak unit.
- Prompts are **fully in Spanish** (`hablar · presente · nosotros`).
- A **👁️ Ver** (reveal) button in every format shows the correct answer(s) when
  you're stuck — it doesn't count toward your score or streak.
- Choose exactly which **tenses/moods** to drill (all indicative, subjunctive,
  imperative and compound tenses are available), grouped by mood in the sidebar.
- Practise the whole **common-verb pool (~115 verbs)** or pick a custom subset.
- Live **scoreboard**: accuracy, current streak, best streak.
- **Accent-aware grading** — a right answer with a missing accent is flagged
  ("casi") rather than marked wrong, so you learn the accents too.
- A rolling **history** of your recent answers.

### 📚 Referencia (reference)
- Look up **any verb** in verbecc's dictionary (~9,700 verbs).
- Full tables for every tense, organised into tabs by mood
  (Indicativo simples / compuestos, Condicional, Subjuntivo, Imperativo).
- Non-personal forms (infinitivo, gerundio, participio) shown at the top.

## Running it

```bash
./run.sh
```

On first run this creates a virtualenv (`../.venv`), installs dependencies, and
launches the app. On later runs it just starts Streamlit. Then open the URL it
prints (usually <http://localhost:8501>).

To run it manually instead:

```bash
python3 -m venv ../.venv
../.venv/bin/pip install -r requirements.txt
../.venv/bin/streamlit run app.py
```

## Project layout

| File | Purpose |
|------|---------|
| `app.py` | Streamlit UI: practice + reference views, scoring, session state. |
| `verb_data.py` | Verb pool, tense metadata, and conjugation helpers over `verbecc`. |
| `requirements.txt` | Python dependencies. |
| `.streamlit/config.toml` | Theme. |
| `run.sh` | One-command launcher (creates the venv on first run). |

## Notes on the conjugation data

- **ML prediction is disabled.** `verbecc` can fall back to a machine-learning
  model for verbs outside its dictionary, but every verb this app uses is in the
  dictionary. Disabling it makes startup instant (no ~75s model-training step)
  and makes unknown look-ups fail cleanly instead of returning a low-confidence
  guess. This is done in code (`verb_data.py`) so it holds after a fresh install.
- **Two data fixes.** `verbecc` ships broken conjugation templates for a couple
  of very common regular `-ar` verbs (`pasar`, `resultar` — their bundled
  templates have empty endings). `verb_data.py` conjugates those by borrowing a
  known-good regular `-ar` model and swapping in the stem, so their tables are
  correct.
