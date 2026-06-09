from groq import Groq
from config import GROQ_API_KEY, LLM_MODEL

_client = Groq(api_key=GROQ_API_KEY)


def generate_response(query, retrieved_chunks):
    """
    Generate a grounded answer from retrieved rule chunks.

    TODO — Milestone 3:

    `retrieved_chunks` is the list returned by retrieve(). Each item is a dict:
      - "text"     : the chunk text
      - "game"     : the game name
      - "distance" : similarity score (you can use this to filter weak matches)

    Before writing code, talk through these with your group:
      - How will you format the chunks into a context block for the prompt?
      - What instructions will stop the model from answering beyond what the
        rules say? (Grounding is the whole point — a confident wrong answer
        is worse than an honest "I don't know.")
      - How will you surface which game each answer comes from?

    Your response should:
      1. Answer using only the retrieved context — not the model's general knowledge
      2. Make clear which game the answer comes from
      3. Say so clearly when the answer isn't in the loaded rules

    Return the response as a plain string.
    """
    if not retrieved_chunks:
        return (
            "I couldn't find anything relevant in the loaded rule books. "
            "Try rephrasing your question — or check that your ingestion pipeline is working."
        )

    # Grounding instruction (system prompt) — from generate-response-spec.md
    system_prompt = (
        "Answer strictly on information provided by the retrieved text. Any "
        "information outside of the retrieved text is strictly forbidden and "
        "must not be used in the answer. Any answer provided must directly "
        "include the source -- do not infer, extrapolate, or fill gaps with "
        "general knowledge. If the retrieved text does not contain the answer, "
        "say the answer is not found in the retrieved text -- do not supply "
        "from other sources."
    )

    # Context block — formatted per the spec's context-formatting field
    context = "\n\n".join(
        f"Game: {chunk['game']}\n"
        f"Text: {chunk['text']}\n"
        f"Distance: {chunk['distance']}"
        for chunk in retrieved_chunks
    )

    user_message = f"Context:\n{context}\n\nQuestion: {query}"

    response = _client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
    )

    return response.choices[0].message.content