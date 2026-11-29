"""Tests del presupuesto de tokens y del razonamiento de Groq.
Tests for the Groq token budget and reasoning effort.

ES: Con 256 tokens gpt-oss-20b gastaba todo razonando y Groq devolvía
    json_validate_failed con la respuesta vacía (visto en Railway).
EN: With 256 tokens gpt-oss-20b spent everything reasoning and Groq returned
    json_validate_failed with an empty answer (seen on Railway).
"""

import json
from types import SimpleNamespace

from rag.src.agent.hybrid import SYSTEM, HybridSelector
from rag.src.agent.llm import MAX_COMPLETION_TOKENS, _completion


def fake_client(seen, content):
    class FakeCompletions:
        def create(self, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content=json.dumps(content)),
            )])

    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))


def hybrid_payload():
    return {
        "anonymized_text": "Su cuenta ha sido bloqueada",
        "fast_threat_type": "phishing",
        "fast_risk_level": "red",
        "allowed_templates": ["FAKE_DO_NOT_TOUCH"],
        "notices": [{"index": 0, "title": "Aviso", "excerpt": "Phishing bancario"}],
    }


def test_hybrid_uses_low_reasoning_and_token_budget():
    seen = {}
    client = fake_client(seen, {"relevance": "yes", "block_template": "FAKE_DO_NOT_TOUCH"})
    selection = HybridSelector("openai/gpt-oss-20b", client=client).select(
        hybrid_payload(), timeout=1
    )
    assert selection.references == [0]
    assert seen["max_completion_tokens"] == MAX_COMPLETION_TOKENS == 512
    assert seen["reasoning_effort"] == "low"


def test_hybrid_prompt_names_the_expected_keys():
    assert "relevance" in SYSTEM and "block_template" in SYSTEM


def test_non_reasoning_model_gets_no_reasoning_parameter():
    seen = {}
    client = fake_client(seen, {"relevance": "no", "block_template": "X"})
    _completion(
        client=client,
        model="llama-3.3-70b-versatile",
        payload={},
        system="s",
        timeout=1,
        max_tokens=MAX_COMPLETION_TOKENS,
    )
    assert "reasoning_effort" not in seen
