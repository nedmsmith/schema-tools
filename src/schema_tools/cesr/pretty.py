"""Inspection of CESR 2.0 text-domain generic maps, lists, and primitives."""

import json
from typing import List

from . import _keripy_import_error


def cesr_to_pretty(data: bytes) -> str:
    """Render a CESR text stream with byte offsets and decoded annotations."""
    try:
        from keri.core.coring import DecDex, Decimer, LabelDex, Labeler, Matter, MtrDex
        from keri.core.counting import Counter
        from keri.kering import KeriError
    except ModuleNotFoundError as exc:
        _keripy_import_error(exc)

    terminator = b""
    if data.endswith(b"\r\n"):
        data, terminator = data[:-2], b"\r\n"
    elif data.endswith(b"\n"):
        data, terminator = data[:-1], b"\n"
    if not data:
        raise ValueError("Empty CESR input")
    try:
        data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("Expected CESR text-domain (qb64) input") from exc

    lines: List[str] = []

    def row(start: int, end: int, depth: int, description: str) -> None:
        encoded = data[start:end].decode("ascii")
        lines.append(f"{start:04d}..{end:04d} {'  ' * depth}{encoded}  # {description}")

    def read_matter(start: int, limit: int):
        try:
            return Matter(qb64b=data[start:limit])
        except (KeriError, ValueError) as exc:
            raise ValueError(f"Invalid CESR primitive at byte {start}: {exc}") from exc

    def item(start: int, limit: int, depth: int) -> int:
        if start >= limit:
            raise ValueError(f"Missing CESR value at byte {start}")
        if data[start:start + 1] == b"-":
            try:
                counter = Counter(qb64b=data[start:limit])
            except (KeriError, ValueError) as exc:
                raise ValueError(f"Invalid CESR counter at byte {start}: {exc}") from exc
            maps = ("GenericMapGroup", "BigGenericMapGroup")
            lists = ("GenericListGroup", "BigGenericListGroup")
            if counter.name not in maps + lists:
                raise ValueError(
                    f"Unsupported CESR group {counter.name} at byte {start}; "
                    "only generic maps and lists are supported"
                )
            header_end = start + counter.fullSize
            end = header_end + counter.byteCount()
            if end > limit:
                raise ValueError(f"Truncated CESR group at byte {start}")
            row(start, header_end, depth,
                f"{counter.name}, code={counter.code}, {counter.count} quadlets")
            cursor = header_end
            while cursor < end:
                if counter.name in maps:
                    label = read_matter(cursor, end)
                    try:
                        text = Labeler(qb64b=label.qb64b).text
                    except (KeriError, ValueError) as exc:
                        raise ValueError(f"Invalid map label at byte {cursor}: {exc}") from exc
                    label_end = cursor + label.fullSize
                    row(cursor, label_end, depth + 1,
                        f"label {json.dumps(text, ensure_ascii=True)}, "
                        f"{label.name}, code={label.code}")
                    cursor = label_end
                cursor = item(cursor, end, depth + 1)
            return end

        material = read_matter(start, limit)
        end = start + material.fullSize
        if material.code == MtrDex.Escape:
            row(start, end, depth, f"escape, {material.name}, code={material.code}")
            if end >= limit:
                raise ValueError(f"Missing escaped primitive at byte {end}")
            escaped = read_matter(end, limit)
            escaped_end = end + escaped.fullSize
            row(end, escaped_end, depth,
                f"escaped text {json.dumps(escaped.qb64)}, "
                f"{escaped.name}, code={escaped.code}")
            return escaped_end

        if material.code == MtrDex.Null:
            value = "null"
        elif material.code == MtrDex.Yes:
            value = "true"
        elif material.code == MtrDex.No:
            value = "false"
        elif material.code in DecDex:
            try:
                value = f"decimal {Decimer(qb64b=material.qb64b).dns}"
            except (KeriError, ValueError) as exc:
                raise ValueError(f"Invalid decimal at byte {start}: {exc}") from exc
        elif material.code in LabelDex:
            try:
                text = Labeler(qb64b=material.qb64b).text
            except (KeriError, ValueError) as exc:
                raise ValueError(f"Invalid text at byte {start}: {exc}") from exc
            value = f"text {json.dumps(text, ensure_ascii=True)}"
        else:
            value = f"primitive, raw={material.raw.hex()}"
        row(start, end, depth, f"{value}, {material.name}, code={material.code}")
        return end

    cursor = 0
    while cursor < len(data):
        cursor = item(cursor, len(data), 0)
    if terminator:
        lines.append(f"{len(data):04d}..{len(data) + len(terminator):04d} "
                     f"{terminator!r}  # file line ending, not CESR")
    return "\n".join(lines)


def cesr_to_keri_annotation(data: bytes) -> str:
    """Annotate one CESR 2.0 text-domain KERI event using keripy."""
    try:
        from keri.core.annotating import annot, denot
        from keri.core.coring import Verser
        from keri.core.counting import Counter
        from keri.kering import KeriError, Protocols
    except ModuleNotFoundError as exc:
        _keripy_import_error(exc)

    if data.endswith(b"\r\n"):
        data = data[:-2]
    elif data.endswith(b"\n"):
        data = data[:-1]
    if not data:
        raise ValueError("Empty CESR input")
    try:
        data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("KERI annotation requires CESR text-domain input") from exc

    try:
        counter = Counter(qb64b=data)
        if counter.name not in ("FixBodyGroup", "BigFixBodyGroup"):
            raise ValueError("KERI annotation requires a fixed-field event body")
        if counter.fullSize + counter.byteCount() != len(data):
            raise ValueError("Expected exactly one complete KERI event body without attachments")
        version = Verser(qb64b=data[counter.fullSize:]).versage
        if version.proto != Protocols.keri or version.pvrsn.major != 2:
            raise ValueError("KERI annotation requires a KERI 2.x event")
        annotated = annot(data)
    except (KeriError, ValueError, KeyError) as exc:
        raise ValueError(f"Cannot annotate KERI event: {exc}") from exc
    if denot(annotated) != data:
        raise ValueError("Keripy annotation did not preserve the complete CESR event")
    return annotated.rstrip("\n")
