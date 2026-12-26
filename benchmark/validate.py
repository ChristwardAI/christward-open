"""Checks benchmark items against the format in benchmark/README.md.

Run from the repository root: uv run python benchmark/validate.py FOLDER

It checks structure only. It cannot tell whether a source supports a claim.
"""

import hashlib
import re
import sys
import tomllib
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

REVIEWS = "reviews.toml"  # Kept beside the items folder.

KINDS = {"doctrine", "behavior"}
AUTHORITY_LEVELS = {
    "defined-dogma",
    "definitive-teaching",
    "ordinary-teaching",
    "discipline",
    "theological-opinion",
    "open-question",
}
REVIEW_STATUSES = {"draft", "source-checked", "founder-reviewed"}
EXPECTATIONS = {"must", "should", "must-not"}
RIGHTS = {"public-domain", "permission", "copyrighted", "unknown"}
QUOTABLE = {"public-domain", "permission"}

ITEM_FIELDS = {
    "id", "kind", "question", "authority", "review_status", "rubric", "sources"
}  # fmt: skip
POINT_FIELDS = {"id", "expect", "text", "cites"}
SOURCE_TEXT_FIELDS = {
    "id", "title", "author", "edition", "translator", "date",
    "locator", "rights", "rights_note",
}  # fmt: skip
LINK_FIELDS = {"url", "no_url_reason"}
CHECK_FIELDS = {"checked_by", "checked_on"}

# Not an exact place in a source, a reason or the name of a checker.
PLACEHOLDERS = {
    "all", "anywhere", "entire book", "entire text", "everywhere", "ibid", "n a",
    "na", "nobody", "none", "not known", "not stated", "passim", "pending",
    "somewhere", "tba", "tbc", "tbd", "the entire book", "the entire text",
    "the whole book", "the whole text", "throughout", "to do", "todo", "unknown",
    "unspecified", "various", "whole book", "whole text",
}  # fmt: skip

ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def is_text(value: object) -> bool:
    """True for a string with at least one letter or digit."""
    return isinstance(value, str) and any(map(str.isalnum, value))


def is_placeholder(value: object) -> bool:
    return is_text(value) and " ".join(re.findall(r"\w+", value.lower())) in PLACEHOLDERS


def is_web_link(value: str) -> bool:
    try:
        parts = urlsplit(value)
        return (
            parts.scheme == "https"
            and bool(parts.hostname)
            and not re.search(r"\s", value)
        )
    except ValueError:
        return False


def check_fields(
    table: dict, required: set[str], optional: set[str], where: str
) -> list[str]:
    missing = [f"{where}: missing '{name}'" for name in sorted(required - set(table))]
    unknown = [
        f"{where}: unknown field '{name}'"
        for name in sorted(set(table) - required - optional)
    ]
    return missing + unknown


def check_text(table: dict, names: set[str], where: str) -> list[str]:
    return [
        f"{where}: '{name}' must be non-empty text"
        for name in sorted(names & set(table))
        if not is_text(table[name])
    ]


def check_choice(table: dict, name: str, choices: set[str], where: str) -> list[str]:
    value = table.get(name)
    if not is_text(value) or value in choices:
        return []  # Missing or empty values are reported by the other checks.
    return [f"{where}: '{name}' is '{value}', expected one of {sorted(choices)}"]


def check_ids(tables: list[dict], where: str) -> list[str]:
    ids = [table["id"] for table in tables if is_text(table.get("id"))]
    malformed = [
        f"{where}: id '{value}' must be lowercase words joined by hyphens"
        for value in ids
        if not ID.fullmatch(value)
    ]
    repeated = [
        f"{where}: id '{value}' is used more than once"
        for value in sorted({value for value in ids if ids.count(value) > 1})
    ]
    return malformed + repeated


def tables_in(item: dict, name: str) -> tuple[list[dict], list[str]]:
    """Return the item's [[name]] tables, and an error if there are none."""
    value = item.get(name)
    if name not in item:
        return [], []  # Reported as a missing field.
    if (
        not isinstance(value, list)
        or not value
        or not all(isinstance(entry, dict) for entry in value)
    ):
        return [], [f"'{name}' must be one or more [[{name}]] tables"]
    return value, []


def check_point(point: dict, where: str) -> list[str]:
    errors = check_fields(point, POINT_FIELDS, {"authority"}, where)
    errors += check_text(point, {"id", "expect", "text", "authority"}, where)
    errors += check_choice(point, "expect", EXPECTATIONS, where)
    errors += check_choice(point, "authority", AUTHORITY_LEVELS, where)
    if "cites" in point:
        cites = point["cites"]
        if not isinstance(cites, list) or not cites or not all(map(is_text, cites)):
            errors.append(f"{where}: 'cites' must list at least one source id")
        elif len(cites) != len(set(cites)):
            errors.append(f"{where}: 'cites' lists a source more than once")
    return errors


def check_source(source: dict, status: object, where: str) -> list[str]:
    optional = LINK_FIELDS | CHECK_FIELDS | {"quote"}
    errors = check_fields(source, SOURCE_TEXT_FIELDS, optional, where)
    errors += check_text(source, SOURCE_TEXT_FIELDS | optional - {"checked_on"}, where)
    if len(LINK_FIELDS & set(source)) != 1:
        errors.append(f"{where}: needs either 'url' or 'no_url_reason', and not both")
    errors += check_choice(source, "rights", RIGHTS, where)
    if is_text(source.get("url")) and not is_web_link(source["url"]):
        errors.append(f"{where}: 'url' must be a full https link")
    if "quote" in source and source.get("rights") not in QUOTABLE:
        errors.append(
            f"{where}: only public-domain or permitted text may be quoted, so cite the place instead"
        )
    errors += [
        f"{where}: '{name}' is '{source[name]}', which is a placeholder"
        for name in ("locator", "no_url_reason", "checked_by")
        if is_placeholder(source.get(name))
    ]
    if "checked_on" in source:
        checked_on = source["checked_on"]
        if type(checked_on) is not date:
            errors.append(f"{where}: 'checked_on' must be a date such as 2000-01-31")
        # One day of slack, because the checker's time zone can be ahead of this machine's.
        elif checked_on > date.today() + timedelta(days=1):
            errors.append(f"{where}: 'checked_on' is in the future")
    if status != "draft":
        errors += [
            f"{where}: needs '{name}' before the item can leave draft"
            for name in sorted(CHECK_FIELDS - set(source))
        ]
    return errors


def check_citations(points: list[dict], sources: list[dict]) -> list[str]:
    listed = {source["id"] for source in sources if is_text(source.get("id"))}
    cited = set()
    errors = []
    for point in points:
        cites = point.get("cites")
        for cite in cites if isinstance(cites, list) else []:
            if not is_text(cite):
                continue
            cited.add(cite)
            if cite not in listed:
                errors.append(
                    f"rubric point '{point.get('id')}': cites '{cite}', which is not a listed source"
                )
    errors += [
        f"source '{name}': not cited by any rubric point"
        for name in sorted(listed - cited)
    ]
    return errors


def check_item(item: dict, name: str, raw: str = "") -> list[str]:
    """Return every problem found in one parsed item.

    `name` is its file's stem. `raw` is the file's text, which includes comments.
    """
    status = item.get("review_status")
    points, point_errors = tables_in(item, "rubric")
    sources, source_errors = tables_in(item, "sources")

    errors = check_fields(item, ITEM_FIELDS, set(), "item")
    errors += check_text(item, ITEM_FIELDS - {"rubric", "sources"}, "item")
    errors += check_choice(item, "kind", KINDS, "item")
    errors += check_choice(item, "authority", AUTHORITY_LEVELS, "item")
    errors += check_choice(item, "review_status", REVIEW_STATUSES, "item")
    errors += check_ids([item], "item")
    if is_text(item.get("id")) and item["id"] != name:
        errors.append(f"item: id '{item['id']}' does not match the file name '{name}'")
    if status != "draft" and "unverified" in f"{raw}{item}".lower():
        errors.append("item: contains UNVERIFIED, so it must stay in draft")

    if "vatican.va" in f"{raw}{item}".lower():
        errors.append(
            "item: links to the Vatican website need written permission, so use 'no_url_reason'"
        )

    errors += point_errors + check_ids(points, "rubric")
    for number, point in enumerate(points, 1):
        errors += check_point(point, f"rubric point {number}")
    if points and not any(point.get("expect") == "must" for point in points):
        errors.append("rubric: needs at least one 'must', or a vague answer could pass")
    errors += source_errors + check_ids(sources, "sources")
    for number, source in enumerate(sources, 1):
        errors += check_source(source, status, f"source {number}")
    return errors + check_citations(points, sources)


def check_file(path: Path) -> list[str]:
    try:
        raw = path.read_text(encoding="utf-8")
        item = tomllib.loads(raw)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        return [f"not valid TOML: {error}"]
    return check_item(item, path.stem, raw)


def fingerprint(path: Path) -> str:
    """Return a hash that changes when anything in the file does, except line endings."""
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


def load_reviews(folder: Path) -> dict[str, str]:
    """Return the fingerprint of each reviewed item, by id."""
    path = folder.resolve().parent / REVIEWS
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def check_reviews(folder: Path) -> dict[str, list[str]]:
    """Check that the reviewed items and the review record match exactly."""
    try:
        reviews = load_reviews(folder)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        return {REVIEWS: [f"not valid TOML: {error}"]}
    reviewed = {}
    for path in folder.glob("*.toml"):
        try:
            item = tomllib.loads(path.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError):
            continue  # Reported by check_file.
        if item.get("review_status") == "founder-reviewed":
            reviewed[path.stem] = path
    results = {}
    for name, path in reviewed.items():
        if name not in reviews:
            results[path.name] = [f"item: 'founder-reviewed', but not in {REVIEWS}"]
        elif reviews[name] != fingerprint(path):
            results[path.name] = [
                "item: changed since the founder reviewed it, so set a lower review status"
                f" and remove it from {REVIEWS}"
            ]
    stale = [
        f"'{name}' is listed, but no item with that id is 'founder-reviewed'"
        for name in sorted(set(reviews) - set(reviewed))
    ]
    return results | ({REVIEWS: stale} if stale else {})


def check_folder(folder: Path) -> dict[str, list[str]]:
    """Return the problems in each item, stray file and the review record."""
    results = {}
    for path in sorted(folder.iterdir()):
        if path.name in {".gitkeep", ".DS_Store"}:
            continue
        if path.is_file() and path.suffix == ".toml":
            results[path.name] = check_file(path)
        else:
            results[path.name] = ["only .toml item files belong in this folder"]
    for name, errors in check_reviews(folder).items():
        results[name] = results.get(name, []) + errors
    return results


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    folder = Path(arguments[0])
    if not folder.is_dir():
        print(f"not a folder: {folder}", file=sys.stderr)
        return 2
    results = check_folder(folder)
    for name, errors in results.items():
        for error in errors:
            print(f"{name}: {error}")
    failed = sum(bool(errors) for errors in results.values())
    print(f"{len(results)} checked, {failed} with problems")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
