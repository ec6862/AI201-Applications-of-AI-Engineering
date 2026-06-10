"""
Quick manual test harness for retrieve().

Run from the project root with your venv active:
    python test_retrieve.py

This bypasses the Gradio UI and the LLM entirely — it just calls
retrieve() and prints the results straight to this terminal, so you can
verify semantic search is working before wiring up the rest.
"""

from retriever import retrieve

# Add or edit queries here to test different games / phrasings.
TEST_QUERIES = [
    "What happens if you roll a 7 in Catan?",
    "How do you get out of Jail in Monopoly?",
    "What is a Wild Draw Four in Uno?",
]

for query in TEST_QUERIES:
    print("=" * 70)
    print(f"QUERY: {query}")
    print("=" * 70)

    results = retrieve(query)
    print(f"Got {len(results)} result(s)\n")

    for i, r in enumerate(results):
        print(f"--- Result {i}  |  game={r['game']}  |  distance={r['distance']:.3f}")
        print(r["text"][:200].strip())
        print()
