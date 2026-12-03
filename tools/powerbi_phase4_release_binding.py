"""Fail-closed Power BI release binding for the MATCHPOINT PBIP model.

This module intentionally performs text-level M/TMDL transformation without importing
the ClickHouse loader. It emits only allowlisted JSON metadata when run as a command.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping


ROOT = Path(__file__).resolve().parents[1]
MODEL_ROOT = ROOT / "analytics" / "powerbi" / "MATCHPOINT_Market_Intelligence.SemanticModel"
TABLE_ROOT = MODEL_ROOT / "definition" / "tables"
PARAMETER_FILE = MODEL_ROOT / "definition" / "expressions.tmdl"
RELEASE_SUFFIX = "__release_"

ANALYTICAL_TABLES = (
    "vw_bridge_opportunity_categories",
    "vw_bridge_opportunity_employment_types",
    "vw_bridge_opportunity_skills",
    "vw_bridge_opportunity_work_modes",
    "vw_dim_categories",
    "vw_dim_dates_standard",
    "vw_dim_locations_active",
    "vw_dim_organizations_active",
    "vw_dim_skills",
    "vw_dim_sources",
    "vw_fct_collection_runs",
    "vw_fct_opportunities",
    "vw_fct_opportunity_sources",
    "vw_kpi_executive_summary",
)


@dataclass(frozen=True)
class Snapshot:
    path: Path
    data: bytes
    text: str
    encoding: str
    sha256: str


@dataclass(frozen=True)
class Change:
    path: Path
    table_identifier: str
    original_sha256: str
    replacement_count: int
    new_data: bytes


class BindingError(ValueError):
    def __init__(self, reason_code: str) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code


def _read_snapshot(path: Path) -> Snapshot:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8-sig"
    else:
        encoding = "utf-8"
    text = data.decode(encoding)
    if "\r\n" in text and "\n" in text.replace("\r\n", ""):
        raise BindingError("mixed_line_endings")
    return Snapshot(path, data, text, encoding, hashlib.sha256(data).hexdigest())


def _relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def _metadata(path: Path, table: str, status: str, count: int, reason: str) -> dict[str, object]:
    return {
        "path": _relative(path),
        "table_identifier": table,
        "transformation_status": status,
        "replacement_count": count,
        "validation_result": status,
        "reason_code": reason,
    }


def _line_indent(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" \t"))]


def _find_m_source(text: str) -> tuple[int, int, str, str]:
    """Return source span, newline, and M indentation; reject unsupported TMDL."""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    partition = None
    source = None
    for index, line in enumerate(lines):
        if re.fullmatch(r"[ \t]*partition[ \t]+[^=\r\n]+=[ \t]*m[ \t]*(?:\r?\n)?", line):
            if partition is not None:
                raise BindingError("ambiguous_partition_declaration")
            partition = index
        if partition is not None and index > partition and re.fullmatch(
            r"[ \t]*source[ \t]*=[ \t]*(?:\r?\n)?", line
        ):
            if source is not None:
                raise BindingError("ambiguous_source_declaration")
            source = index
    if partition is None:
        raise BindingError("missing_m_partition")
    if source is None:
        raise BindingError("missing_source_assignment")
    partition_indent = len(_line_indent(lines[partition]))
    end = len(lines)
    for index in range(source + 1, len(lines)):
        line = lines[index]
        if line.strip() and len(_line_indent(line)) <= partition_indent:
            end = index
            break
    start_offset = sum(len(line) for line in lines[: source + 1])
    end_offset = sum(len(line) for line in lines[:end])
    first_m_line = next((line for line in lines[source + 1 : end] if line.strip()), "")
    return start_offset, end_offset, newline, _line_indent(first_m_line)


def _mask_comments(text: str) -> str:
    """Mask comments while preserving all quoted M text and character offsets."""
    output = list(text)
    index = 0
    in_string = False
    in_block_comment = False
    while index < len(text):
        if in_block_comment:
            if text.startswith("*/", index):
                output[index] = " "
                output[index + 1] = " "
                index += 2
                in_block_comment = False
            elif text[index] not in "\r\n":
                output[index] = " "
                index += 1
            else:
                index += 1
            continue
        if in_string:
            if text[index] == '"':
                if index + 1 < len(text) and text[index + 1] == '"':
                    index += 2
                else:
                    in_string = False
                    index += 1
            else:
                index += 1
            continue
        if text.startswith("//", index):
            while index < len(text) and text[index] not in "\r\n":
                output[index] = " "
                index += 1
            continue
        if text.startswith("/*", index):
            output[index] = " "
            output[index + 1] = " "
            index += 2
            in_block_comment = True
            continue
        if text[index] == '"':
            in_string = True
        index += 1
    if in_block_comment or in_string:
        raise BindingError("unterminated_m_comment_or_string")
    return "".join(output)


def _top_level_in(m_text: str) -> int:
    masked = _mask_comments(m_text)
    depth = 0
    in_string = False
    candidate = None
    index = 0
    while index < len(masked):
        char = masked[index]
        if char == '"':
            if index + 1 < len(masked) and masked[index + 1] == '"':
                index += 2
                continue
            in_string = not in_string
        if in_string:
            index += 1
            continue
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth < 0:
                raise BindingError("unbalanced_m_expression")
        elif depth == 0 and masked.startswith("in", index):
            before = masked[index - 1] if index else " "
            after = masked[index + 2] if index + 2 < len(masked) else " "
            if before.isspace() and after.isspace():
                candidate = index
        index += 1
    if in_string or depth != 0:
        raise BindingError("unbalanced_m_expression")
    if candidate is None:
        raise BindingError("missing_m_in_marker")
    return candidate


def _validate_parameter(snapshot: Snapshot) -> None:
    declaration_pattern = re.compile(
        r"(?m)^[ \t]*expression[ \t]+pPinnedReleaseId[ \t]*=[ \t]*"
    )
    declarations = list(declaration_pattern.finditer(snapshot.text))
    if len(declarations) != 1:
        raise BindingError("parameter_declaration_count_invalid")

    text = snapshot.text
    position = declarations[0].end()
    if position >= len(text) or text[position] != '"':
        raise BindingError("parameter_default_not_text")
    position += 1
    while position < len(text):
        if text[position] == '"':
            if position + 1 < len(text) and text[position + 1] == '"':
                position += 2
                continue
            position += 1
            break
        if text[position] in "\r\n":
            raise BindingError("parameter_default_multiline_unsupported")
        position += 1
    else:
        raise BindingError("parameter_default_unterminated")

    while position < len(text) and text[position].isspace():
        position += 1
    if not text.startswith("meta", position):
        raise BindingError("parameter_metadata_missing")
    position += len("meta")
    while position < len(text) and text[position].isspace():
        position += 1
    if position >= len(text) or text[position] != "[":
        raise BindingError("parameter_metadata_brackets_missing")
    position += 1
    metadata_start = position
    in_string = False
    metadata_end = None
    while position < len(text):
        character = text[position]
        if in_string:
            if character == '"':
                if position + 1 < len(text) and text[position + 1] == '"':
                    position += 2
                    continue
                in_string = False
        elif character == '"':
            in_string = True
        elif character == "]":
            metadata_end = position
            break
        position += 1
    if metadata_end is None or in_string:
        raise BindingError("parameter_metadata_unterminated")

    metadata = text[metadata_start:metadata_end]
    parts = []
    part_start = 0
    in_string = False
    index = 0
    while index < len(metadata):
        if metadata[index] == '"':
            if in_string and index + 1 < len(metadata) and metadata[index + 1] == '"':
                index += 2
                continue
            in_string = not in_string
        elif metadata[index] == "," and not in_string:
            parts.append(metadata[part_start:index])
            part_start = index + 1
        index += 1
    parts.append(metadata[part_start:])
    values = {}
    assignment_pattern = re.compile(
        r"^[ \t]*([A-Za-z][A-Za-z0-9_]*)[ \t]*=[ \t]*(true|false|\"(?:\"\"|[^\"])*\")[ \t]*$"
    )
    for part in parts:
        assignment = assignment_pattern.fullmatch(part)
        if assignment is None:
            raise BindingError("parameter_metadata_assignment_invalid")
        key, value = assignment.groups()
        if key in values:
            raise BindingError("parameter_metadata_duplicate")
        values[key] = value.strip('"')
    if values.get("IsParameterQuery") != "true" or values.get("Type") != "Text" or values.get("IsParameterQueryRequired") != "true":
        raise BindingError("parameter_metadata_invalid")

    trailing = text[metadata_end + 1 :].strip()
    if trailing and not re.match(r"^expression[ \t]+", trailing):
        raise BindingError("parameter_declaration_trailing_content")


def _transform_partition(snapshot: Snapshot, table: str) -> Change:
    start, end, newline, m_indent = _find_m_source(snapshot.text)
    m_text = snapshot.text[start:end]
    if _top_level_in(m_text) < 0:
        raise BindingError("missing_m_in_marker")
    if "pPinnedReleaseId" in m_text or "ReleaseId" in m_text:
        raise BindingError("release_binding_already_present_or_ambiguous")
    let_match = re.search(r"(?m)^(?P<indent>[ \t]*)let[ \t]*(?:\r?\n|$)", m_text)
    if let_match is None:
        raise BindingError("missing_m_let_marker")
    indent = let_match.group("indent") + "    "
    navigation_patterns = [
        re.compile(rf"(?P<key>Name|Item)[ \t]*=[ \t]*\"{re.escape(table)}\""),
    ]
    masked = _mask_comments(m_text)
    matches = [match for pattern in navigation_patterns for match in pattern.finditer(masked)]
    if len(matches) != 1:
        raise BindingError("navigation_identifier_missing_or_ambiguous")
    match = matches[0]
    key = match.group("key")
    replacement = f'{key}={key}Identifier & "{RELEASE_SUFFIX}" & ReleaseId'
    # The identifier assignment is deliberately inserted as a separate M step so the
    # physical name is not reconstructed from a filename or an inferred value.
    identifier_line = f'{indent}{key}Identifier = "{table}",{newline}'
    insertion = f"{indent}ReleaseId = Text.Trim(Text.From(pPinnedReleaseId)),{newline}"
    updated = m_text[: let_match.end()] + identifier_line + insertion + m_text[let_match.end() :]
    masked = _mask_comments(updated)
    navigation_matches = [
        match
        for pattern in navigation_patterns
        for match in pattern.finditer(masked)
    ]
    if len(navigation_matches) != 1:
        raise BindingError("navigation_identifier_missing_or_ambiguous")
    match = navigation_matches[0]
    updated = updated[: match.start()] + replacement + updated[match.end() :]
    if updated.count(f'{key}Identifier = "{table}"') != 1:
        raise BindingError("logical_identifier_binding_invalid")
    if RELEASE_SUFFIX not in updated or "ReleaseId" not in updated:
        raise BindingError("release_table_binding_missing")
    new_text = snapshot.text[:start] + updated + snapshot.text[end:]
    new_data = new_text.encode(snapshot.encoding)
    return Change(snapshot.path, table, snapshot.sha256, 1, new_data)


def _transform_release_metadata(snapshot: Snapshot) -> Change:
    start, end, newline, _ = _find_m_source(snapshot.text)
    m_text = snapshot.text[start:end]
    _top_level_in(m_text)
    if "pPinnedReleaseId" in m_text or "ReleaseId" in m_text:
        raise BindingError("release_binding_already_present_or_ambiguous")
    let_match = re.search(r"(?m)^(?P<indent>[ \t]*)let[ \t]*(?:\r?\n|$)", m_text)
    if let_match is None:
        raise BindingError("missing_m_let_marker")
    indent = let_match.group("indent") + "    "
    insertion = f"{indent}ReleaseId = Text.Trim(Text.From(pPinnedReleaseId)),{newline}"
    updated = m_text[: let_match.end()] + insertion + m_text[let_match.end() :]
    if "ValidReleaseRows =" not in updated or "ValidatedRelease =" not in updated:
        raise BindingError("release_metadata_validation_shape_unsupported")
    # Replace only the validated table's predicate, preserving the existing source,
    # status, completeness, types, and error branch.
    predicate = re.compile(
        r"(?P<prefix>ValidReleaseRows[ \t]*=[ \t]*Table\.SelectRows\([^\r\n]+each[ \t]+)(?P<condition>[^\r\n]+)(?P<suffix>\),[ \t]*\r?\n[ \t]*ValidatedRelease[ \t]*=)"
    )
    match = predicate.search(updated)
    if match is None or "[release_id]" not in match.group("condition"):
        raise BindingError("release_metadata_predicate_unsupported")
    condition = match.group("condition")
    if "Text.Trim(Text.From([release_id])) = ReleaseId" not in condition:
        condition = f"Text.Trim(Text.From([release_id])) = ReleaseId and {condition}"
    updated = updated[: match.start("condition")] + condition + updated[match.end("condition") :]
    if "ReleaseId" not in updated or "Text.Trim(Text.From([release_id])) = ReleaseId" not in updated:
        raise BindingError("release_metadata_pinned_filter_missing")
    new_text = snapshot.text[:start] + updated + snapshot.text[end:]
    return Change(snapshot.path, "vw_active_release_info", snapshot.sha256, 1, new_text.encode(snapshot.encoding))


def plan_changes(root: Path = ROOT) -> tuple[list[Change], list[dict[str, object]]]:
    parameter = _read_snapshot(root / PARAMETER_FILE.relative_to(ROOT))
    _validate_parameter(parameter)
    changes: list[Change] = []
    results: list[dict[str, object]] = []
    release_path = root / TABLE_ROOT.relative_to(ROOT) / "vw_active_release_info.tmdl"
    for table in ("vw_active_release_info",) + ANALYTICAL_TABLES:
        path = root / TABLE_ROOT.relative_to(ROOT) / f"{table}.tmdl"
        snapshot = _read_snapshot(path)
        try:
            change = _transform_release_metadata(snapshot) if table == "vw_active_release_info" else _transform_partition(snapshot, table)
            changes.append(change)
            results.append(_metadata(path, table, "planned", change.replacement_count, "complete_expression_validated"))
        except BindingError as exc:
            results.append(_metadata(path, table, "unresolved", 0, exc.reason_code))
    if len(changes) != 15:
        raise BindingError("complete_model_plan_not_validated")
    return changes, results


def _stage(path: Path, data: bytes) -> Path:
    handle = tempfile.NamedTemporaryFile(prefix=".powerbi-stage-", dir=path.parent, delete=False)
    try:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
        return Path(handle.name)
    finally:
        handle.close()


def _file_identity(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return stat.st_dev, stat.st_ino


def apply_changes(changes: Iterable[Change], replace: Callable[[str, str], None] = os.replace) -> None:
    changes = list(changes)
    for change in changes:
        if hashlib.sha256(change.path.read_bytes()).hexdigest() != change.original_sha256:
            raise BindingError("original_fingerprint_changed")
    staged: dict[Path, Path] = {}
    backups: dict[Path, Path] = {}
    replaced: list[tuple[Change, tuple[int, int], str]] = []
    try:
        for change in changes:
            staged[change.path] = _stage(change.path, change.new_data)
            backups[change.path] = _stage(change.path, change.path.read_bytes())
        for change in changes:
            if hashlib.sha256(change.path.read_bytes()).hexdigest() != change.original_sha256:
                raise BindingError("original_fingerprint_changed")
            replace(str(staged[change.path]), str(change.path))
            replaced.append((change, _file_identity(change.path), hashlib.sha256(change.new_data).hexdigest()))
    except Exception as exc:
        rollback_conflict = False
        for change, expected_identity, expected_sha256 in reversed(replaced):
            try:
                current_identity = _file_identity(change.path)
                current_sha256 = hashlib.sha256(change.path.read_bytes()).hexdigest()
                if current_identity != expected_identity or current_sha256 != expected_sha256:
                    rollback_conflict = True
                    continue
                replace(str(backups[change.path]), str(change.path))
            except Exception:
                rollback_conflict = True
        if rollback_conflict:
            raise BindingError("rollback_conflict") from exc
        if isinstance(exc, BindingError) and exc.reason_code == "original_fingerprint_changed":
            raise BindingError("original_fingerprint_changed") from exc
        raise BindingError("staged_write_rolled_back") from exc
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)
        for path in backups.values():
            path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        changes, results = plan_changes()
        if args.apply:
            apply_changes(changes)
            for result in results:
                result["transformation_status"] = "applied"
                result["validation_result"] = "applied"
        print(json.dumps(results, separators=(",", ":")))
        return 0
    except BindingError as exc:
        print(json.dumps({"transformation_status": "blocked", "validation_result": "blocked", "reason_code": exc.reason_code}, separators=(",", ":")))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
