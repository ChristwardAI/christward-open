# ChristwardAI

An independent lab building AI for Catholics, so that AI represents Catholic teaching truthfully and Catholics have responsible ways to use it. Start with the [overview](docs/overview.md).

This project is at an early stage. The first benchmark scores are in [`benchmark/results/`](benchmark/results/2026-12-25/report.md). The library and the search and answer system are still being built.

> ChristwardAI is an independent project. It is not affiliated with or approved by the Catholic Church. This version was made with AI assistance and reviewed by its creator, not by clergy or a theologian. It may contain errors and has no religious authority. For guidance, consult Church documents or speak with a priest.

## Layout

| Path | What goes there |
|---|---|
| [`benchmark/`](benchmark/README.md) | Tests of how faithfully models represent Church teaching |
| [`library/`](library/README.md) | Catholic texts with recorded sources and rights |
| [`rag/`](rag/README.md) | Finds library passages that fit a question, and has a model answer from them |
| [`docs/`](docs/overview.md) | The overview and [decision records](docs/decisions/README.md) |
| `tests/`, `tools/` | Automated checks |

## Run the checks

Install [uv](https://docs.astral.sh/uv/), then run:

```sh
uv run pytest
```

Every pull request runs these tests and a [gitleaks](https://github.com/gitleaks/gitleaks) scan of the Git history for secrets.

## Report a mistake

Open an issue on GitHub. Say where the mistake is and, for a point of Church teaching, which source shows it. Issues are public, so leave out anything private. Corrections to benchmark results are listed [with the results](benchmark/results/2026-12-25/report.md#corrections).

## Licenses

| What | License |
|---|---|
| Code, tests, settings and prompts | [Apache-2.0](LICENSE) |
| Documents, benchmark results, and our notes and records about library texts | [CC BY 4.0](LICENSES/CC-BY-4.0.txt), credited to "ChristwardAI" |
| Library texts, in each work's `source/` and `passages/` folders | Not ours. In the public domain in the United States. Other countries have not been checked. Each `work.toml` has the details |
| Saved model replies in `rag/results/` | We claim no rights in them |

[More about this choice](docs/decisions/0001-licenses.md).
