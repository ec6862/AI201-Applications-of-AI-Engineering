"""
Milestone 5 (part 2 of 2) — Interface
=====================================

A Gradio front-end for the RAG pipeline. This is the box labeled
"User Query" in planning.md > Architecture: the user types a plain-language
question, optionally filters to one professor, and gets back a grounded
answer plus the source reviews it was built from.

This file is deliberately thin — all the real work (retrieval + grounded
generation) lives in generate.py / embed_and_retrieve.py. The interface
just collects inputs, calls generate.answer(), and renders
`answer + source list`.

Prerequisites (run these once, in order):
    python ingest_and_chunk.py        # Milestone 3 -> chunks.json
    python embed_and_retrieve.py build # Milestone 4 -> chroma_db/
    # then put your Groq key in .env (see .env.example)

Run the app:
    python app.py
    # then open the local URL Gradio prints (http://127.0.0.1:7860)
"""

from __future__ import annotations

import gradio as gr

from embed_and_retrieve import TOP_K
from generate import answer, format_sources, list_professors

# --- UI configuration -------------------------------------------------------

TITLE = "The Unofficial Guide — Binghamton CS Professor Reviews"
DESCRIPTION = (
    "Ask about a CS professor and get an answer grounded in real "
    "RateMyProfessors student reviews. Every answer shows the exact reviews "
    "it was built from."
)
EXAMPLE_QUESTIONS = [
    "Which professor is the best to take for CS310?",
    "Does Steven Moore assign weekly homework or big projects?",
    "How does Bartenstein prepare his lectures?",
    "How are Lijun Yin's homeworks?",
]

# "(any professor)" maps to no filter; the rest map to a metadata filter.
ANY_PROFESSOR = "(any professor)"


# --- Glue: inputs -> generate.answer() -> rendered output -------------------

def ask(question: str, professor: str, k: int) -> str:
    """Run one query and return Markdown: the answer followed by its sources.

    This is the single callback wired to the Submit button. It normalizes
    the UI inputs, calls the generation layer, and renders the required
    `answer + source list` format as one Markdown string.
    """
    question = (question or "").strip()
    if not question:
        return "Please enter a question."

    prof_filter = None if professor == ANY_PROFESSOR else professor

    try:
        result = answer(question, k=int(k), professor=prof_filter)
    except Exception as exc:  # surface config/runtime errors in the UI
        return f"⚠️ **Error:** {exc}"

    return f"### Answer\n\n{result.text}\n\n---\n\n{format_sources(result.hits)}"


# --- Gradio layout skeleton -------------------------------------------------

def build_demo() -> gr.Blocks:
    """Construct the Gradio Blocks app (layout only; logic is in `ask`)."""
    professor_choices = [ANY_PROFESSOR] + list_professors()

    with gr.Blocks(title=TITLE) as demo:
        gr.Markdown(f"# {TITLE}\n\n{DESCRIPTION}")

        with gr.Row():
            # --- Left column: inputs ---
            with gr.Column(scale=2):
                question = gr.Textbox(
                    label="Your question",
                    placeholder="e.g. How hard are Lijun Yin's exams?",
                    lines=2,
                )
                with gr.Row():
                    professor = gr.Dropdown(
                        choices=professor_choices,
                        value=ANY_PROFESSOR,
                        label="Filter by professor (fixes cross-professor mix-ups)",
                    )
                    k = gr.Slider(
                        minimum=1, maximum=10, value=TOP_K, step=1,
                        label="Reviews to retrieve (top-k)",
                    )
                submit = gr.Button("Ask", variant="primary")
                gr.Examples(examples=EXAMPLE_QUESTIONS, inputs=question)

            # --- Right column: output (answer + sources) ---
            with gr.Column(scale=3):
                output = gr.Markdown(label="Answer")

        # Wire the button (and Enter in the textbox) to the callback.
        submit.click(ask, inputs=[question, professor, k], outputs=output)
        question.submit(ask, inputs=[question, professor, k], outputs=output)

    return demo


if __name__ == "__main__":
    build_demo().launch()
