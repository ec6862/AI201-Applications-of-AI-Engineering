"""
Milestone 5 (part 1 of 2) — Generation
======================================

Implements stage 6 of the pipeline in planning.md:

    6. Generation  (LLM via Groq, grounded on retrieved review chunks)

This module is the bridge between retrieval and the user. It:

    1. calls `retrieve()` from embed_and_retrieve.py to fetch the top-k
       most relevant review chunks for a question,
    2. formats those chunks into a numbered, source-tagged context block,
    3. sends {grounding instructions + context + question} to a Groq chat
       model, and
    4. returns a structured `Answer` (the model's text + the exact source
       chunks it was given) so the interface can show an answer AND a
       source list.

The actual grounding rules — the instruction that stops the model from
answering beyond the retrieved reviews — live in the GROUNDING REQUIREMENTS
block below and are intentionally left for you to write (Milestone 5 asks
you to design and justify them). Everything around that block is wired up
and runnable.

Usage (CLI, for quick testing without the UI):
    python generate.py "How does Bartenstein prepare his lectures?"
    python generate.py "Are the homeworks hard?" --professor "Lijun Yin" -k 5
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from embed_and_retrieve import TOP_K, retrieve

# --- Configuration ----------------------------------------------------------

BASE_DIR = Path(__file__).parent
CHUNKS_PATH = BASE_DIR / "chunks.json"

load_dotenv(BASE_DIR / ".env")

# Groq model + sampling. Temperature is kept low: this is a factual,
# grounded task, so we want the model to stick to the reviews, not to be
# "creative." Override the model with GROQ_MODEL in your .env if you like.
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
TEMPERATURE = 0.2
MAX_TOKENS = 600


# ============================================================================
#  GROUNDING REQUIREMENTS   —   ✏️  FILL THIS IN YOURSELF
# ============================================================================
#  This string is the system prompt. It is the single most important part of
#  Milestone 5: it is what forces the model to answer ONLY from the retrieved
#  reviews instead of from its own training data.
#
#  Write the rules you want the model to follow. Things worth deciding on
#  (see planning.md > Anticipated Challenges, which these rules should
#  directly address):
#
#    - Use ONLY the numbered reviews in the context. If the context does not
#      contain the answer, say so plainly instead of guessing.
#    - How should the model cite? (e.g. reference reviews by their [n] number
#      so the answer lines up with the Sources list the UI prints.)
#    - Cross-professor contamination (Challenge #3): if the question names a
#      professor, the answer must not attribute another professor's reviews
#      to them.
#    - Rating polarization (Challenge #2): reviews skew to 1s and 5s — should
#      the model acknowledge disagreement / both sides rather than pick one?
#    - Temporal drift (Challenge #1): each review carries a date — should
#      recent reviews be weighted over old ones?
#    - Tone/length: short, neutral, student-facing summary.
#
#  Keep it as a plain instruction block. The retrieved context and the
#  question are appended automatically in build_messages() below — do NOT
#  paste reviews in here.
# ----------------------------------------------------------------------------
GROUNDING_INSTRUCTIONS = "Answer the question using only the information in the provided documents. If the documents don't contain enough information to answer, say 'I don't have enough information on that', and do not use outside context. Every answer should be cited with a reference by their number and date. If a professor is named in the question, the answer must not contain another professor's name. If the top reviews have polarizing disagreements, acknowledge so in the answer."
# \
# TODO: Write your grounding rules here.

# (Until you fill this in, the model will still run, but it has no instruction
# to stay grounded in the retrieved reviews — so treat any answer as unverified.)
# """
# ============================================================================


# --- Result type ------------------------------------------------------------

@dataclass
class Answer:
    """The full result of one grounded generation, ready to display.

    Carries both the model's answer text AND the exact chunks it was given,
    so the interface can render `answer + source list` and a reader can
    verify every claim against a real review.
    """
    question: str
    text: str          # the model's grounded answer
    hits: list[dict]   # the retrieved chunks (from retrieve()), in rank order


# --- Context formatting -----------------------------------------------------

def format_context(hits: list[dict]) -> str:
    """Render retrieved chunks into a numbered, source-tagged context block.

    Each chunk becomes one `[n]` entry whose tag exposes the metadata the
    grounding rules can lean on (professor, course, score, difficulty, date).
    The `[n]` numbers line up with format_sources(), so when the model cites
    "[2]" the reader can find source 2 in the Sources list.
    """
    lines: list[str] = []
    for n, h in enumerate(hits, 1):
        m = h.get("metadata", {})
        tag = (
            f"professor={m.get('professor')!r} course={m.get('course')!r} "
            f"score={m.get('score')} difficulty={m.get('difficulty')} "
            f"date={m.get('date')!r}"
        )
        lines.append(f"[{n}] ({tag})\n{h['text']}")
    return "\n\n".join(lines)


def format_sources(hits: list[dict]) -> str:
    """Render the retrieved chunks as a human-readable Markdown source list.

    This is the "source list" half of the required `answer + source list`
    output format. Numbering matches format_context() so citations in the
    answer ([1], [2], ...) point at the right source here.
    """
    if not hits:
        return "_No sources retrieved._"

    lines = ["**Sources**", ""]
    for n, h in enumerate(hits, 1):
        m = h.get("metadata", {})
        prof = m.get("professor", "Unknown")
        course = f" — {m.get('course')}" if m.get("course") else ""
        score = m.get("score")
        difficulty = m.get("difficulty")
        date = m.get("date", "n/a")
        url = m.get("url", "")
        stats = f"score {score}/5 · difficulty {difficulty}/5 · {date}"
        header = f"{n}. **{prof}{course}** ({stats})"
        if url:
            header += f" — [RateMyProfessors]({url})"
        lines.append(header)
        lines.append(f"   > {h['text']}")
        lines.append("")
    return "\n".join(lines)


# --- Groq call --------------------------------------------------------------

@lru_cache(maxsize=1)
def get_client() -> Groq:
    """Create the Groq client once, reading GROQ_API_KEY from the env/.env."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_key_here":
        raise RuntimeError(
            "GROQ_API_KEY is not set. Copy .env.example to .env and paste "
            "your key from https://console.groq.com"
        )
    return Groq(api_key=api_key)


def build_messages(question: str, hits: list[dict]) -> list[dict]:
    """Assemble the chat messages: grounding rules + context + question.

    The grounding instructions are the system message; the retrieved
    context and the user's question are the user message. This keeps your
    fill-in rules cleanly separated from the per-query data.
    """
    context = format_context(hits) if hits else "(no reviews retrieved)"
    user_content = (
        f"Context — retrieved student reviews:\n\n{context}\n\n"
        f"Question: {question}"
    )
    return [
        {"role": "system", "content": GROUNDING_INSTRUCTIONS},
        {"role": "user", "content": user_content},
    ]


def answer(question: str, k: int = TOP_K, professor: str | None = None) -> Answer:
    """Retrieve context for `question`, generate a grounded answer, return both.

    Args:
        question: the plain-language user question.
        k: how many chunks to retrieve (planning.md default = 3).
        professor: optional exact professor name. Passed straight through to
            retrieve() as a metadata filter — the planning.md fix for
            cross-professor contamination (Challenge #3).

    Returns:
        An `Answer` with the model's text and the chunks it was grounded on.
    """
    hits = retrieve(question, k=k, professor=professor)

    if not hits:
        return Answer(
            question=question,
            text="I couldn't find any relevant reviews for that question.",
            hits=[],
        )

    completion = get_client().chat.completions.create(
        model=GROQ_MODEL,
        messages=build_messages(question, hits),
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
    )
    text = completion.choices[0].message.content.strip()
    return Answer(question=question, text=text, hits=hits)


# --- Helpers for the interface ----------------------------------------------

@lru_cache(maxsize=1)
def list_professors() -> list[str]:
    """Return the sorted set of professor names, for the UI's filter dropdown.

    Reads chunks.json (cheap, no model load) rather than opening ChromaDB.
    """
    if not CHUNKS_PATH.exists():
        return []
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    names = {c["metadata"].get("professor") for c in chunks}
    return sorted(n for n in names if n)


# --- CLI (test generation without launching the UI) -------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Milestone 5: grounded generation.")
    ap.add_argument("question", help="the question to answer")
    ap.add_argument("-k", type=int, default=TOP_K, help=f"top-k (default {TOP_K})")
    ap.add_argument("--professor", help="restrict to one professor (exact name)")
    args = ap.parse_args()

    result = answer(args.question, k=args.k, professor=args.professor)
    print(f"\nQ: {result.question}\n")
    print(result.text)
    print("\n" + "-" * 70 + "\n")
    print(format_sources(result.hits))


if __name__ == "__main__":
    main()
