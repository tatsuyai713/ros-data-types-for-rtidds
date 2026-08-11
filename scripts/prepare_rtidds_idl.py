#!/usr/bin/env python3
"""Prepare ROS IDL for RTI native writer loans when the type is fixed-size.

RTI Connext implements Modern C++ DataWriter::get_loan() for generated
SHMEM_REF types.  SHMEM_REF is only valid for fixed-size IDL types, so this
script conservatively follows includes and adds the transfer-mode annotation
only when neither the type nor any dependency contains a string, wstring, or
sequence.
"""

import argparse
import hashlib
import re
from pathlib import Path
from typing import Iterable, Optional, Set


COMMENT_RE = re.compile(r"/\*.*?\*/|//[^\n]*", re.DOTALL)
INCLUDE_RE = re.compile(r'^\s*#\s*include\s+["<]([^">]+)[">]', re.MULTILINE)
DYNAMIC_RE = re.compile(r"\b(?:string|wstring)\s*(?:<[^>]*>)?|\bsequence\s*<")
STRUCT_RE = re.compile(r"(?m)^(?P<indent>[ \t]*)(?P<struct>struct\s+[A-Za-z_]\w*\s*\{)")


def without_comments(text: str) -> str:
    return COMMENT_RE.sub("", text)


def resolve_include(name: str, current: Path, roots: Iterable[Path]) -> Optional[Path]:
    candidates = [current.parent / name]
    candidates.extend(root / name for root in roots)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def collect_dependencies(path: Path, roots: Iterable[Path], seen: Set[Path]) -> bool:
    """Return True only if path and all resolvable IDL dependencies are fixed."""
    path = path.resolve()
    if path in seen:
        return True
    seen.add(path)
    text = path.read_text(encoding="utf-8")
    stripped = without_comments(text)
    if DYNAMIC_RE.search(stripped):
        return False
    for include in INCLUDE_RE.findall(stripped):
        dependency = resolve_include(include, path, roots)
        # Unknown dependencies are treated as dynamic rather than risking an
        # invalid SHMEM_REF annotation.
        if dependency is None or not collect_dependencies(dependency, roots, seen):
            return False
    return True


def dependency_digest(paths: Iterable[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(str(path).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--include", action="append", default=[], type=Path)
    args = parser.parse_args()

    source = args.source.resolve()
    roots = [root.resolve() for root in args.include]
    seen: Set[Path] = set()
    fixed = collect_dependencies(source, roots, seen)
    text = source.read_text(encoding="utf-8")

    if fixed and "@transfer_mode(SHMEM_REF)" not in without_comments(text):
        text = STRUCT_RE.sub(
            lambda match: "{}@transfer_mode(SHMEM_REF)\n{}{}".format(
                match.group("indent"), match.group("indent"), match.group("struct")
            ),
            text,
        )

    header = "// RTI loan preparation: {}; dependency-hash={}\n".format(
        "SHMEM_REF" if fixed else "standard", dependency_digest(seen)
    )
    prepared = header + text
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not args.output.exists() or args.output.read_text(encoding="utf-8") != prepared:
        args.output.write_text(prepared, encoding="utf-8")

    print("{}: {}".format(source, "native-writer-loan" if fixed else "heap-fallback"))


if __name__ == "__main__":
    main()
