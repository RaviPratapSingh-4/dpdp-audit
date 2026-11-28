import argparse
import json

from app.llm.client import LLMClient

ap = argparse.ArgumentParser()
ap.add_argument("--only", choices=["groq", "gemini"])
a = ap.parse_args()

SCHEMA = {
    "type": "object",
    "properties": {"shares_with_third_parties": {"type": "boolean"}, "quote": {"type": "string"}},
    "required": ["shares_with_third_parties", "quote"],
    "additionalProperties": False,
}

r = LLMClient().complete_json(
    "You classify privacy policy sentences. Copy the quote exactly from the sentence.",
    "Sentence: We share your email address with our advertising partners.",
    SCHEMA, "sharing_check", order=(a.only,) if a.only else None)
print(r.provider, r.model, f"{r.latency_s:.1f}s")
print(json.dumps(r.data, indent=2))