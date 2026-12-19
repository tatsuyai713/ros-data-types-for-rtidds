#!/usr/bin/env python3
"""Make rtiddsgen C++11 output source-compatible with ROS 2 messages."""

from __future__ import annotations

import re
import sys
from pathlib import Path


def matching_brace(text: str, opening: int) -> int:
    depth = 0
    for pos in range(opening, len(text)):
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
            if depth == 0:
                return pos
    raise ValueError("unbalanced generated class")


def camel_to_snake(name: str) -> str:
    value = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", value).lower()


def patch_public_structs(text: str) -> str:
    """rtiddsgen 4.7 emits public structs. Keep their native loan layout intact."""
    def aliases(match: re.Match) -> str:
        name = match.group(1)
        return (match.group(0)
                + f"\n            using SharedPtr = std::shared_ptr<{name}>;"
                + f"\n            using ConstSharedPtr = std::shared_ptr<const {name}>;\n")

    patched = re.sub(
        r"\bstruct\s+NDDSUSERDllExport\s+(\w+)\s*\{(?!\s*using SharedPtr\b)",
        aliases, text,
    )
    if patched != text and "#include <memory>" not in patched:
        patched = patched.replace("#include ", "#include <memory>\n#include ", 1)
    return patched


def patch_class(path: Path, class_name: str) -> list[str]:
    text = path.read_text()
    match = re.search(
        r"\bclass\s+(?:NDDSUSERDllExport\s+)?" + re.escape(class_name) + r"\s*\{",
        text,
    )
    if not match:
        return []

    opening = text.find("{", match.start())
    closing = matching_brace(text, opening)
    body = text[opening + 1 : closing]
    private_sections = list(re.finditer(r"(?m)^(\s*)private\s*:\s*$", body))
    if not private_sections:
        return []
    private = private_sections[-1]
    raw_fields = re.findall(
        r"(?m)^\s*(?:::)?[\w:<>,\s*&]+\s+(\w+)\s*(?:\{[^;]*\})?\s*;\s*$",
        body[private.end() :],
    )
    fields = [
        raw[2:-1] if raw.startswith("m_") and raw.endswith("_") else raw
        for raw in raw_fields
    ]
    if not fields:
        return []

    for field in fields:
        # RTI emits all C++11 accessors inline and none contains nested braces.
        accessor = re.compile(
            r"(?ms)^[ \t]*(?:[\w:<>,\s*&]+\s+)?"
            + re.escape(field)
            + r"\s*\([^)]*\)\s*(?:const\s*)?(?:noexcept\s*)?\{[^{}]*\}\s*\n"
        )
        body = accessor.sub("", body)

    private_sections = list(re.finditer(r"(?m)^(\s*)private\s*:\s*$", body))
    private = private_sections[-1]
    body = body[: private.start()] + private.group(1) + "public:" + body[private.end() :]
    for field in fields:
        body = re.sub(r"\bm_" + re.escape(field) + r"_\b", field, body)

    alias_block = (
        f"\n            using SharedPtr = std::shared_ptr<{class_name}>;"
        f"\n            using ConstSharedPtr = std::shared_ptr<const {class_name}>;\n"
    )
    public = re.search(r"(?m)^(\s*)public\s*:\s*$", body)
    if public and "using SharedPtr" not in body:
        body = body[: public.end()] + alias_block + body[public.end() :]

    declaration = text[match.start() : opening]
    if "enable_shared_from_this" not in declaration:
        declaration = declaration.rstrip() + f" : public std::enable_shared_from_this<{class_name}> "
    text = text[: match.start()] + declaration + "{" + body + text[closing:]
    if "#include <memory>" not in text:
        include = re.search(r"(?m)^#include ", text)
        insert_at = include.start() if include else 0
        text = text[:insert_at] + "#include <memory>\n" + text[insert_at:]
    path.write_text(text)
    return fields


def patch_generated_references(root: Path, fields: set[str]) -> None:
    receivers = r"(?:sample|sample_|other|other_|_other|instance|_val_)"
    for path in list(root.rglob("*.cxx")) + list(root.rglob("*.hpp")):
        text = path.read_text()
        original = text
        for field in fields:
            text = re.sub(r"(\.|->)m_" + re.escape(field) + r"_\b", r"\1" + field, text)
            text = re.sub(
                r"(\b" + receivers + r"(?:\.|->))" + re.escape(field) + r"\s*\(\s*\)",
                r"\1" + field,
                text,
            )
            text = re.sub(r"\bm_" + re.escape(field) + r"_\b", field, text)
            text = text.replace("this->" + field, field)
            # reset_sample() uses generated setter calls with one simple
            # argument; public-field output needs an assignment instead.
            text = re.sub(
                r"(\b" + receivers + r"(?:\.|->))" + re.escape(field)
                + r"\s*\(([^()]*?)\)\s*;",
                r"\1" + field + r" = \2;",
                text,
            )
        if text != original:
            path.write_text(text)


def service_wrappers(root: Path) -> None:
    for request in root.rglob("*_request.hpp"):
        response = request.with_name(request.name.replace("_request.hpp", "_response.hpp"))
        if not response.exists():
            continue
        service_name = request.name[: -len("_request.hpp")]
        camel = "".join(part.capitalize() for part in service_name.split("_"))
        pkg = request.parent.parent.name
        kind = request.parent.name
        guard = f"{pkg}__{kind}__{service_name}_HPP".upper()
        request_type = camel + "_Request"
        response_type = camel + "_Response"
        wrapper = request.with_name(service_name + ".hpp")
        content = (
            f"#ifndef {guard}\n#define {guard}\n\n"
            f'#include "{request.name}"\n#include "{response.name}"\n\n'
            f"namespace {pkg} {{ namespace {kind} {{\n"
            f"struct {camel} {{\n"
            f"  using Request = {request_type};\n  using Response = {response_type};\n"
            f"}};\n}} }}\n\n#endif  // {guard}\n"
        )
        if not wrapper.exists() or wrapper.read_text() != content:
            wrapper.write_text(content)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} GENERATED_ROOT", file=sys.stderr)
        return 2
    root = Path(sys.argv[1]).resolve()

    type_headers = [
        path
        for path in root.rglob("*.hpp")
        if not path.name.endswith("Plugin.hpp") and not path.name.endswith("_rtidds.hpp")
        and path.with_suffix(".cxx").exists()
    ]
    renames: dict[str, str] = {}
    renamed: list[tuple[Path, str]] = []
    for header in root.rglob("*_rtidds.hpp"):
        base = header.name[: -len("_rtidds.hpp")]
        renames[base + ".hpp"] = header.name
    for header in type_headers:
        base = header.stem
        target = header.with_name(base + "_rtidds.hpp")
        header.rename(target)
        renames[header.name] = target.name
        renamed.append((target, base))

    # Generated files include dependency headers by basename.
    for path in list(root.rglob("*.hpp")) + list(root.rglob("*.cxx")):
        text = path.read_text()
        original = text
        text = re.sub(r"(?:_rtidds)+\.hpp", "_rtidds.hpp", text)
        text = re.sub(r"((?:dds|rti)/[^\"\n]*?)_rtidds\.hpp", r"\1.hpp", text)
        text = re.sub(r"([A-Za-z0-9_]+/(?:msg|srv|action)/[A-Z][A-Za-z0-9_]*Plugin)_rtidds\.hpp", r"\1.hpp", text)
        for old, new in renames.items():
            text = text.replace(f'"{old}"', f'"{new}"')
        text = re.sub(
            r"([A-Za-z0-9_]+/(?:msg|srv|action)/[A-Z][A-Za-z0-9_]*?)(?<!Plugin)(?<!_rtidds)\.hpp",
            r"\1_rtidds.hpp",
            text,
        )
        if text != original:
            path.write_text(text)

    all_fields: set[str] = set()
    for header in root.rglob("*_rtidds.hpp"):
        original = header.read_text()
        generated_text = patch_public_structs(original)
        if generated_text != original:
            header.write_text(generated_text)
        class_names = re.findall(
            r"\bclass\s+(?:NDDSUSERDllExport\s+)?(\w+)\s*(?:[^;{]*)\{",
            generated_text,
        )
        for class_name in class_names:
            all_fields.update(patch_class(header, class_name))

        file_class_name = header.name[: -len("_rtidds.hpp")]
        snake = camel_to_snake(file_class_name)
        guard = f"{header.parent.parent.name}__{header.parent.name}__{snake}_HPP".upper()
        wrapper = header.with_name(snake + ".hpp")
        wrapper_content = (
            f"#ifndef {guard}\n#define {guard}\n\n"
            f'#include "{header.name}"\n\n#endif  // {guard}\n'
        )
        if not wrapper.exists() or wrapper.read_text() != wrapper_content:
            wrapper.write_text(wrapper_content)

    # Recover field names when this idempotent patcher is run again on an
    # already-renamed build tree (for example after an interrupted build).
    for source in root.rglob("*.cxx"):
        all_fields.update(re.findall(r"\bthis->(\w+)\b", source.read_text()))

    patch_generated_references(root, all_fields)
    service_wrappers(root)
    print(f"Patched {len(renamed)} RTI DDS type header(s) under {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
