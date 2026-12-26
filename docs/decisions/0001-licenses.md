# 0001: Licenses

Status: accepted

## Decided

The founder decided this on 2026-12-25:

- **Code: [Apache-2.0](../../LICENSE).** This covers programs, tests, settings and prompts.
- **Writing: [CC BY 4.0](../../LICENSES/CC-BY-4.0.txt).** This covers documents, published benchmark results, and our notes and records about library texts. Credit it to "ChristwardAI".

They cover only what we made ourselves:

- **Library texts keep their own rights.** Each `work.toml` records them. We claim nothing in the texts, including where a passage file holds a text next to our notes.
- **Saved model replies**, such as those in `rag/results/`, are not ours to license. We claim no rights in them.
- **Other people's code** keeps its own license. This repository holds none. The packages it uses are named in `pyproject.toml` and downloaded separately.
- **The private benchmark questions** are not published, so they have no license.

**Still open:** datasets and model weights. Each gets its own decision before release, because the terms of the models used to make them matter. The recommendations below still stand for those.

## What needed deciding

Which licenses to use for the open parts of the project: code and pipelines, the benchmark and datasets, and model weights. It had to be settled before the first public release. Without a license, default copyright law applies and [others may not reproduce, distribute or build on the work](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). On GitHub, other users may still view and fork a public repository.

Choose carefully, because people who already have a copy keep their rights under the license it came with. Later versions can use a different one.

This is a plain-language summary, not legal advice.

## Recommendation

| Part | License |
|---|---|
| Code and pipelines | Apache-2.0 |
| Benchmark, datasets and documentation we write | CC BY 4.0 |
| Model weights | Apache-2.0 where the base model's license allows it, otherwise the terms the base model requires |
| Library texts | No new license. Record each text's own rights |

This lets anyone use, check and build on the work, including commercially, as long as they keep the required notices and give credit.

## Options

### Code and pipelines

| Option | For | Against |
|---|---|---|
| **Apache-2.0** | Permissive. [Includes a patent grant and requires changed files to be marked](https://www.apache.org/licenses/LICENSE-2.0) | Longer, with a few more conditions |
| MIT | Permissive and very short | No explicit patent grant |
| AGPL-3.0 | Modified versions offered over a network must share their source | Puts off some users and companies |

### Benchmark, datasets and documentation

Creative Commons [recommends against using its licenses for software](https://creativecommons.org/faq/), so data and code need separate choices.

| Option | For | Against |
|---|---|---|
| **CC BY 4.0** | Anyone can reuse it with credit, a link to the license and a note of changes | Others can keep their adapted versions closed |
| CC BY-SA 4.0 | [Adaptations must use the same license](https://creativecommons.org/licenses/by-sa/4.0/) | Harder to combine with data under other licenses |
| CC0 | The fewest barriers | No credit required |

A non-commercial license is not recommended. It would stop many legitimate users, and the overview describes these parts as open.

### Model weights

The base model's license decides what is possible, so check it before tuning. The choice then is between a permissive license such as Apache-2.0 and passing on the base model's own terms.

## Limits

- These licenses cover only what we have the right to license. Public-domain texts stay public domain, and Creative Commons says its licenses [should not be applied to works in the worldwide public domain](https://creativecommons.org/faq/).
- A license only works where there are rights to license. The US Copyright Office says AI output is protected only where a person contributed enough expression, and that [prompts alone are not enough](https://www.copyright.gov/newsnet/2025/1060.html). This could limit the license on synthetic data and AI-written code.
- Synthetic data also depends on the terms of the model that generated it. Record those terms for each dataset.
- A license cannot stop someone from training on the benchmark. Leak tests are still needed.

## Result

The license files are in the repository, and the [README](../../README.md#licenses) says what each one covers.
