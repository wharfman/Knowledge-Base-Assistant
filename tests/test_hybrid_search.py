import pytest

from src.impl.datastore import Datastore, RankedResult, reciprocal_rank_fusion
from src.interface.base_datastore import SearchResult


def ranked(chunk_id: int, channel_score: float = 1.0) -> RankedResult:
    return RankedResult(
        chunk_id=chunk_id,
        result=SearchResult(
            content=f"chunk {chunk_id}",
            source=f"doc.md#chunk-{chunk_id}",
            file_name="doc.md",
            score=channel_score,
        ),
    )


def test_rrf_rewards_results_present_in_both_rankings() -> None:
    semantic = [ranked(1, 0.99), ranked(2, 0.75), ranked(3, 0.50)]
    lexical = [ranked(3, 25.0), ranked(2, 10.0), ranked(4, 8.0)]

    results = reciprocal_rank_fusion([semantic, lexical], top_k=4, rank_constant=60)

    assert [result.content for result in results] == ["chunk 3", "chunk 2", "chunk 1", "chunk 4"]
    assert results[0].score == pytest.approx(1 / 63 + 1 / 61)
    assert results[1].score == pytest.approx(2 / 62)


def test_rrf_uses_ranks_not_raw_channel_scores() -> None:
    semantic = [ranked(1, 0.0001), ranked(2, 999_999.0)]

    results = reciprocal_rank_fusion([semantic], top_k=2, rank_constant=60)

    assert [result.content for result in results] == ["chunk 1", "chunk 2"]
    assert results[0].score == pytest.approx(1 / 61)
    assert results[1].score == pytest.approx(1 / 62)


def test_rrf_deduplicates_a_channel_and_validates_constant() -> None:
    results = reciprocal_rank_fusion([[ranked(1), ranked(1)]], top_k=2)
    assert len(results) == 1

    with pytest.raises(ValueError, match="rank_constant"):
        reciprocal_rank_fusion([], top_k=1, rank_constant=-1)


def test_datastore_search_runs_both_channels_before_fusion(monkeypatch) -> None:
    datastore = object.__new__(Datastore)
    calls: list[tuple[str, int]] = []

    monkeypatch.setattr(datastore, "get_vector", lambda query: [0.1, 0.2])

    def semantic(vector: list[float], limit: int) -> list[RankedResult]:
        assert vector == [0.1, 0.2]
        calls.append(("semantic", limit))
        return [ranked(1)]

    def lexical(query: str, limit: int) -> list[RankedResult]:
        assert query == "route table"
        calls.append(("lexical", limit))
        return [ranked(2)]

    monkeypatch.setattr(datastore, "_semantic_search", semantic)
    monkeypatch.setattr(datastore, "_bm25_search", lexical)

    results = datastore.search("route table", top_k=2)

    assert calls == [("semantic", 20), ("lexical", 20)]
    assert {result.content for result in results} == {"chunk 1", "chunk 2"}
