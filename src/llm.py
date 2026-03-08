from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL

client = Groq(api_key=GROQ_API_KEY)

def ask(query: str, context_chunks: list) -> str:
    if not context_chunks:
        return "❌ Nothing found in your notes for that query."

    context_text = ""
    sources = set()
    for text, meta in context_chunks:
        context_text += f"\n---\n{text}"
        sources.add(meta["source"])

    sources_str = ", ".join(sorted(sources))

    system_prompt = """You are a personal knowledge assistant.
Answer ONLY from the provided notes context.
Be concise. Format commands/code in code blocks.
If the answer isn't in the notes, say exactly: "Not found in your notes."
Always end your answer with: Source: <filename>"""

    user_prompt = f"""Notes context:
{context_text}

Question: {query}
Sources available: {sources_str}"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt}
        ],
        temperature=0.1,
        max_tokens=1024
    )
    return response.choices[0].message.content