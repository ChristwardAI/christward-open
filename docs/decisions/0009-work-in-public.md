# 0009: Working in public

Status: accepted

## Decided

The founder decided on 2026-12-25 that all work moves to one public repository, `christward-open`.

- **It starts fresh,** with one commit. The earlier private repository was written for private use, so its history and pull requests are not published. It is kept, but no longer used.
- **Every branch, pull request and comment is public right away,** including drafts and mistakes.
- **The benchmark questions stay in their own private repository,** with the answers and grades. A script, `tools/check_private.py`, looks for their wording before each push. It can't notice a hint, so people and AI writing here have to.
- **Mistakes are reported** as issues.

## Options

| Option | For | Against |
|---|---|---|
| Private work, public copy | Nothing goes public by accident. Drafts and reviews stay private | Two repositories. The public one can fall behind |
| **All work in public** | One repository. Everyone sees the work as it happens | Every draft, pull request and mistake is public at once, and can't be taken back |

The first was recommended, because it is easy to change later and the second is not. The founder chose the second.
