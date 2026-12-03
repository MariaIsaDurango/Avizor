"""Deterministic, private tests for offline Phase 3 evaluation tooling."""

import pytest

from rag.scripts.audit_log_privacy import audit_tree
from rag.scripts.compare_corpus_audits import compare
from rag.scripts.evaluate_retrieval_threshold import evaluate


def test_threshold_rejects_nonmatching_query():
    rows = [
        {"query_id": "positive", "distance": "0.30", "relevant": "1"},
        {"query_id": "negative", "distance": "0.40", "relevant": "0"},
    ]
    report = evaluate(rows, thresholds=(0.35, 0.45))
    assert report["results"][0]["relevant_queries_retrieved"] == 1
    assert report["results"][0]["no_match_rejection_rate"] == 1
    assert report["results"][1]["no_match_queries_with_false_positive"] == 1


def test_threshold_rejects_invalid_data():
    with pytest.raises(ValueError):
        evaluate([{"query_id": "q", "distance": "nan", "relevant": "1"}])
    with pytest.raises(ValueError):
        evaluate([{"query_id": "q", "distance": "0.1", "relevant": "maybe"}])


def test_static_log_audit_no_content_leak(tmp_path):
    secret = "SYNTHETIC_SECRET_MARKER_DO_NOT_PRINT"
    (tmp_path / "sample.py").write_text(
        f'logger.info("{secret}", sms_text)\n', encoding="utf-8"
    )
    report = audit_tree(tmp_path)
    assert report["findings"][0]["rule"] == "potential_sensitive_log_argument"
    assert secret not in str(report)


def test_log_audit_flags_parse_errors_without_source(tmp_path):
    (tmp_path / "broken.py").write_text("def broken(:\n", encoding="utf-8")
    report = audit_tree(tmp_path)
    assert report["findings"][0]["rule"] == "parse_error"


def test_compare_corpus_reports():
    report = {
        "chunks": 122,
        "distinct_urls": 43,
        "chunks_per_source": {"osi": 50},
        "fingerprint": "abc",
        "embedding_revision": "xyz",
    }
    assert compare(report, report)["all_summary_fields_match"]
    altered = {**report, "fingerprint": "other"}
    assert not compare(report, altered)["all_summary_fields_match"]


def test_threshold_reports_candidate_precision_not_misleading_query_precision():
    rows = [
        {"query_id": "q1", "distance": "0.10", "relevant": "1"},
        {"query_id": "q1", "distance": "0.11", "relevant": "0"},
        {"query_id": "q1", "distance": "0.12", "relevant": "0"},
        {"query_id": "q2", "distance": "0.25", "relevant": "0"},
    ]
    report = evaluate(rows, thresholds=(0.2,))
    result = report["results"][0]
    assert result["candidate_precision"] == pytest.approx(1 / 3)
    assert result["query_success_proxy"] == 1.0
    assert result["accepted_irrelevant_candidates"] == 2
    assert result["candidate_recall_within_labeled_pool"] == 1.0


def test_reject_empty_and_bad_thresholds():
    with pytest.raises(ValueError):
        evaluate([])
    with pytest.raises(ValueError):
        evaluate(
            [{"query_id": "q", "distance": "0.1", "relevant": "1"}], thresholds=(-1,)
        )


def test_official_but_unrelated_notice_is_currently_accepted():
    """Characterize the current semantic-relevance limitation."""
    from datetime import date

    from rag.src.agent.graph import output_from_selection
    from rag.src.agent.llm import Selection
    from rag.src.agent.retriever import RetrievedNotice

    notice = RetrievedNotice(
        chunk_id="unrelated-official-notice",
        text="Aviso sobre la estafa del familiar en apuros.",
        source="osi",
        url="https://www.incibe.es/ciudadania/blog/la-estafa-del-familiar-en-apuros",
        title="La estafa del familiar en apuros",
        published_at=date(2026, 4, 1),
        distance=0.1721,
        synthetic=False,
    )

    state = {
        "text": "Tu paquete está retenido. Paga 1,95 euros.",
        "risk": "red",
        "threat": "smishing",
        "confidence": 0.9,
        "templates": ["FAKE_DO_NOT_TOUCH"],
        "technical": [],
        "notices": [notice],
        "selection": Selection(
            block_template="FAKE_DO_NOT_TOUCH",
            references=[0],
        ),
    }

    output = output_from_selection(state)

    assert any(
        item.get("type") == "official_notice" and item.get("url") == notice.url
        for item in output["evidence"]
    )


def test_graph_accepts_official_but_unrelated_notice():
    """Document current behavior across retrieval, selection and validation."""
    from datetime import date
    from time import monotonic

    import pytest

    pytest.importorskip("langgraph.graph")

    from rag.src.agent.graph import build_graph
    from rag.src.agent.llm import Selection
    from rag.src.agent.retriever import RetrievedNotice

    url = "https://www.incibe.es/ciudadania/blog/la-estafa-del-familiar-en-apuros"

    notice = RetrievedNotice(
        chunk_id="unrelated-official-notice",
        text="Aviso sobre la estafa del familiar en apuros.",
        source="osi",
        url=url,
        title="La estafa del familiar en apuros",
        published_at=date(2026, 4, 1),
        distance=0.1721,
        synthetic=False,
    )

    class FakeRetriever:
        def retrieve(self, text, threat):
            assert threat == "smishing"
            return [notice]

    class FakeSelector:
        def select(self, payload, *, timeout):
            assert payload["notices"][0]["title"] == notice.title
            return Selection(
                block_template="FAKE_DO_NOT_TOUCH",
                references=[0],
            )

    graph = build_graph(FakeRetriever(), FakeSelector())

    result = graph.invoke(
        {
            "text": "Tu paquete está retenido. Paga 1,95 euros.",
            "risk": "red",
            "threat": "smishing",
            "confidence": 0.9,
            "templates": ["FAKE_DO_NOT_TOUCH"],
            "technical": [],
            "deadline": monotonic() + 10,
        }
    )

    output = result["output"]

    assert output["risk_level"] == "red"
    assert output["block_template"] == "FAKE_DO_NOT_TOUCH"
    assert any(
        item.get("type") == "official_notice" and item.get("url") == url
        for item in output["evidence"]
    )


def test_graph_without_notices_does_not_invoke_selector():
    """No retrieved evidence means no enriched agent output."""
    from time import monotonic

    import pytest

    pytest.importorskip("langgraph.graph")

    from rag.src.agent.graph import build_graph

    class EmptyRetriever:
        def retrieve(self, text, threat):
            return []

    class SelectorMustNotRun:
        def select(self, payload, *, timeout):
            raise AssertionError("Selector must not run when no notices exist")

    graph = build_graph(EmptyRetriever(), SelectorMustNotRun())

    result = graph.invoke(
        {
            "text": "Consulta sin avisos oficiales disponibles",
            "risk": "amber",
            "threat": "smishing",
            "confidence": 0.6,
            "templates": ["UNSURE_CALL_FAMILY"],
            "technical": [],
            "deadline": monotonic() + 10,
        }
    )

    assert result.get("notices") == []
    assert result.get("output") is None


def test_graph_rejects_selector_abstention():
    """An abstention cannot become a published official reference."""
    from datetime import date
    from time import monotonic

    import pytest

    pytest.importorskip("langgraph.graph")

    from rag.src.agent.graph import build_graph
    from rag.src.agent.llm import Selection
    from rag.src.agent.retriever import RetrievedNotice

    notice = RetrievedNotice(
        chunk_id="unrelated-official-notice",
        text="Aviso sobre la estafa del familiar en apuros.",
        source="osi",
        url=("https://www.incibe.es/ciudadania/blog/la-estafa-del-familiar-en-apuros"),
        title="La estafa del familiar en apuros",
        published_at=date(2026, 4, 1),
        distance=0.1721,
        synthetic=False,
    )

    class FakeRetriever:
        def retrieve(self, text, threat):
            return [notice]

    class AbstainingSelector:
        def select(self, payload, *, timeout):
            return Selection(
                block_template="FAKE_DO_NOT_TOUCH",
                references=[-1],
            )

    graph = build_graph(FakeRetriever(), AbstainingSelector())

    with pytest.raises(ValueError, match="Invalid references"):
        graph.invoke(
            {
                "text": "Tu paquete está retenido. Paga 1,95 euros.",
                "risk": "red",
                "threat": "smishing",
                "confidence": 0.9,
                "templates": ["FAKE_DO_NOT_TOUCH"],
                "technical": [],
                "deadline": monotonic() + 10,
            }
        )
