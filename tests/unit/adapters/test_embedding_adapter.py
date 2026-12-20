import numpy as np
import pytest

from ai_cv_assistant.adapters import embedding_adapter as embedding_adapter_module
from ai_cv_assistant.adapters.embedding_adapter import EmbeddingAdapter
from ai_cv_assistant.adapters.errors import EmbeddingComputationError, EmbeddingModelLoadError
from ai_cv_assistant.config import AppSettings


@pytest.fixture(autouse=True)
def clear_embedding_model_cache() -> None:
    embedding_adapter_module._MODEL_CACHE.clear()  # pyright: ignore[reportPrivateUsage]


class FakeSentenceTransformer:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self.calls: list[list[str]] = []

    def encode(self, texts: list[str], convert_to_numpy: bool = True) -> np.ndarray:
        self.calls.append(texts)
        return np.array(
            [[float(index + 1), float(index)] for index, _ in enumerate(texts)], dtype=np.float32
        )


class OneDimensionalSentenceTransformer(FakeSentenceTransformer):
    def encode(self, texts: list[str], convert_to_numpy: bool = True) -> np.ndarray:
        self.calls.append(texts)
        return np.array([1.0, 2.0, 3.0], dtype=np.float32)


class BrokenEncodeSentenceTransformer(FakeSentenceTransformer):
    def encode(self, texts: list[str], convert_to_numpy: bool = True) -> np.ndarray:
        raise RuntimeError("encode failed")


def test_embedding_adapter_uses_injected_model() -> None:
    model = FakeSentenceTransformer("test-model")
    adapter = EmbeddingAdapter(model=model)

    embeddings = adapter.embed_texts(["alpha", "beta"])

    assert embeddings.shape == (2, 2)
    assert model.calls == [["alpha", "beta"]]


def test_embedding_adapter_loads_model_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded_models: list[str] = []

    class TestSentenceTransformer(FakeSentenceTransformer):
        def __init__(self, model_name: str) -> None:
            loaded_models.append(model_name)
            super().__init__(model_name)

    monkeypatch.setattr(
        "ai_cv_assistant.adapters.embedding_adapter.SentenceTransformer",
        TestSentenceTransformer,
    )
    settings = AppSettings.model_validate({"EMBEDDING_MODEL": "custom-model"})

    adapter = EmbeddingAdapter(settings=settings)
    embeddings = adapter.embed_texts(["alpha"])

    assert loaded_models == ["custom-model"]
    assert embeddings.shape == (1, 2)


def test_embedding_adapter_delays_model_loading_until_first_embedding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loaded_models: list[str] = []

    class TestSentenceTransformer(FakeSentenceTransformer):
        def __init__(self, model_name: str) -> None:
            loaded_models.append(model_name)
            super().__init__(model_name)

    monkeypatch.setattr(
        "ai_cv_assistant.adapters.embedding_adapter.SentenceTransformer",
        TestSentenceTransformer,
    )

    adapter = EmbeddingAdapter(
        settings=AppSettings.model_validate({"EMBEDDING_MODEL": "custom-model"})
    )

    assert loaded_models == []

    adapter.embed_texts(["alpha"])

    assert loaded_models == ["custom-model"]


def test_embedding_adapter_reuses_cached_model_across_instances(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loaded_models: list[str] = []

    class TestSentenceTransformer(FakeSentenceTransformer):
        def __init__(self, model_name: str) -> None:
            loaded_models.append(model_name)
            super().__init__(model_name)

    monkeypatch.setattr(
        "ai_cv_assistant.adapters.embedding_adapter.SentenceTransformer",
        TestSentenceTransformer,
    )
    settings = AppSettings.model_validate({"EMBEDDING_MODEL": "custom-model"})

    first_adapter = EmbeddingAdapter(settings=settings)
    second_adapter = EmbeddingAdapter(settings=settings)

    first_adapter.embed_texts(["alpha"])
    second_adapter.embed_texts(["beta"])

    assert loaded_models == ["custom-model"]


def test_embedding_adapter_uses_distinct_cache_entries_per_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loaded_models: list[str] = []

    class TestSentenceTransformer(FakeSentenceTransformer):
        def __init__(self, model_name: str) -> None:
            loaded_models.append(model_name)
            super().__init__(model_name)

    monkeypatch.setattr(
        "ai_cv_assistant.adapters.embedding_adapter.SentenceTransformer",
        TestSentenceTransformer,
    )

    EmbeddingAdapter(
        settings=AppSettings.model_validate({"EMBEDDING_MODEL": "model-a"})
    ).embed_texts(["alpha"])
    EmbeddingAdapter(
        settings=AppSettings.model_validate({"EMBEDDING_MODEL": "model-b"})
    ).embed_texts(["beta"])

    assert loaded_models == ["model-a", "model-b"]


def test_embedding_adapter_rejects_empty_inputs() -> None:
    adapter = EmbeddingAdapter(model=FakeSentenceTransformer("test-model"))

    with pytest.raises(EmbeddingComputationError):
        adapter.embed_texts([])


def test_embedding_adapter_reshapes_one_dimensional_outputs() -> None:
    adapter = EmbeddingAdapter(model=OneDimensionalSentenceTransformer("test-model"))

    embeddings = adapter.embed_texts(["alpha"])

    assert embeddings.shape == (1, 3)


def test_embedding_adapter_wraps_encode_errors() -> None:
    adapter = EmbeddingAdapter(model=BrokenEncodeSentenceTransformer("test-model"))

    with pytest.raises(EmbeddingComputationError):
        adapter.embed_texts(["alpha"])


def test_cosine_similarity_returns_expected_value() -> None:
    similarity = EmbeddingAdapter.cosine_similarity(
        np.array([1.0, 0.0], dtype=np.float32),
        np.array([1.0, 1.0], dtype=np.float32),
    )

    assert similarity == pytest.approx(0.7071067, rel=1e-5)


def test_cosine_similarity_rejects_zero_vector() -> None:
    with pytest.raises(EmbeddingComputationError):
        EmbeddingAdapter.cosine_similarity(
            np.array([0.0, 0.0], dtype=np.float32),
            np.array([1.0, 1.0], dtype=np.float32),
        )


def test_cosine_similarity_rejects_mismatched_lengths() -> None:
    with pytest.raises(EmbeddingComputationError):
        EmbeddingAdapter.cosine_similarity(
            np.array([1.0, 0.0], dtype=np.float32),
            np.array([1.0, 1.0, 0.0], dtype=np.float32),
        )


def test_embedding_adapter_wraps_model_load_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    class BrokenSentenceTransformer:
        def __init__(self, model_name: str) -> None:
            raise RuntimeError(f"cannot load {model_name}")

    monkeypatch.setattr(
        "ai_cv_assistant.adapters.embedding_adapter.SentenceTransformer",
        BrokenSentenceTransformer,
    )

    adapter = EmbeddingAdapter(settings=AppSettings.model_validate({"EMBEDDING_MODEL": "broken"}))

    with pytest.raises(EmbeddingModelLoadError):
        adapter.embed_texts(["alpha"])
