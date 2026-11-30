"""Tests de los motivos registrados cuando el agente no da resultado.
Tests for the reasons logged when the agent gives no result.

ES: En Railway el agente devolvía None sin dejar rastro. Ahora cada descarte
    deja un motivo fijo en los logs, nunca el texto ni la respuesta del modelo.
EN: On Railway the agent returned None without a trace. Each discard now logs a
    fixed reason, never the text or the model answer.
"""

import logging

from rag.src.agent.graph import AgentEngine

SECRET = "Hola [NAME], su cuenta ES00 secreta"


def state(**overrides):
    base = {
        "text": SECRET,
        "risk": "red",
        "threat": "phishing",
        "confidence": 0.9,
        "templates": ["FAKE_DO_NOT_TOUCH"],
        "technical": [],
    }
    return {**base, **overrides}


class Graph:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error

    def invoke(self, _state):
        if self.error:
            raise self.error
        return self.result


def run(caplog, graph, **overrides):
    engine = AgentEngine(graph, timeout=2)
    # ES/EN: as in test_issue43_agent, skip the optional LangSmith wrapper
    engine._invoke = engine.graph.invoke
    with caplog.at_level(logging.WARNING):
        result = engine.analyze(state(**overrides))
    engine.close()
    return result, caplog.text


def test_abstention_is_logged_without_content(caplog):
    result, logs = run(caplog, Graph(error=ValueError("Model abstained")))
    assert result is None
    assert "model abstained" in logs
    assert SECRET not in logs


def test_model_errors_log_only_the_type(caplog):
    result, logs = run(caplog, Graph(error=RuntimeError(SECRET)))
    assert result is None
    assert "RAG failed: RuntimeError" in logs
    assert SECRET not in logs


def test_empty_output_logs_notice_count(caplog):
    result, logs = run(caplog, Graph(result={"output": None, "notices": [1, 2]}))
    assert result is None
    assert "2 notices retrieved" in logs


def test_long_text_is_logged(caplog):
    result, logs = run(caplog, Graph(result={"output": {}}), text="a" * 1201)
    assert result is None
    assert "longer than 1200" in logs
