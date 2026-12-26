"""The open models: some turn text into numbers that capture its meaning, one judges
how well a passage answers a question."""

from dataclasses import dataclass

BATCH = 32
MAX_TOKENS = 1024


@dataclass(frozen=True)
class Config:
    repository: str
    revision: str
    question: str
    passage: str
    options: dict


# The wording around each text comes from the model's own page.
MODELS = {
    "embeddinggemma-2": Config(
        "google/embeddinggemma-2",
        "f9972ac22e696a105c482202646979e33e4b5a1e",
        "task: question answering | query: {text}",
        "title: {title} | text: {text}",
        {"config_kwargs": {"vision_config": None, "audio_config": None}},
    ),
    "qwen3-embedding-0.6b": Config(
        "Qwen/Qwen3-Embedding-0.6B",
        "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3",
        "Instruct: Given a question about the Catholic faith, retrieve passages that "
        "answer it\nQuery:{text}",
        "{title}\n{text}",
        {},
    ),
}


class Model:
    def __init__(self, config: Config):
        from sentence_transformers import SentenceTransformer

        self.config = config
        self.model = SentenceTransformer(
            config.repository, revision=config.revision, **config.options
        )
        self.model.max_seq_length = MAX_TOKENS

    def question(self, text: str):
        return self._encode([self.config.question.format(text=text)])[0]

    def passages(self, titles_and_texts: list[tuple[str, str]]):
        texts = [self.config.passage.format(title=t, text=x) for t, x in titles_and_texts]
        return self._encode(texts, progress=True)

    def _encode(self, texts: list[str], progress: bool = False):
        return self.model.encode(
            texts, batch_size=BATCH, normalize_embeddings=True, show_progress_bar=progress
        )


class Judge:
    """Reads a question and a passage together, which is slower but more accurate."""

    REPOSITORY = "Qwen/Qwen3-Reranker-0.6B"
    REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"

    def __init__(self):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(self.REPOSITORY, revision=self.REVISION, max_length=600)

    def __call__(self, question: str, texts: list[str]) -> list[float]:
        pairs = [(question, text) for text in texts]
        scores = self.model.predict(pairs, batch_size=8, show_progress_bar=False)
        return [float(score) for score in scores]
