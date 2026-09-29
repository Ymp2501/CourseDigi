"""Tiny structural checker: validates JSON against the interfaces in web/src/api/types.ts.

It parses `export interface X { ... }` and `export type X = ...;` declarations (enough of
TypeScript for that file: optional `?`, `T[]`, inline `{ a: T; b?: U }` objects, string
literal unions, `| null`) and checks that
  * every required key is present, no unknown keys are present (optional keys may be absent),
  * nested values match recursively, primitive types and literal unions match.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

TYPES_TS = Path(__file__).resolve().parents[2] / "web/src/api/types.ts"


def _strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def _split_top(body: str, seps: str) -> list[str]:
    out, depth, cur = [], 0, []
    for ch in body:
        if ch in "{(<[":
            depth += 1
        elif ch in "})>]":
            depth -= 1
        if depth == 0 and ch in seps:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def parse_members(body: str) -> dict[str, tuple[str, bool]]:
    """'a: T; b?: U' -> {a: (T, required), b: (U, optional)}"""
    members: dict[str, tuple[str, bool]] = {}
    for stmt in _split_top(body, ";\n"):
        m = re.match(r"^(\w+)(\?)?\s*:\s*(.+)$", stmt, flags=re.S)
        if m:
            members[m.group(1)] = (m.group(3).strip().rstrip(","), m.group(2) is None)
    return members


class TsTypes:
    def __init__(self, path: Path = TYPES_TS):
        src = _strip_comments(path.read_text(encoding="utf-8"))
        self.interfaces: dict[str, dict[str, tuple[str, bool]]] = {}
        self.aliases: dict[str, str] = {}
        for m in re.finditer(r"export interface (\w+)(?:\s+extends\s+(\w+))?\s*\{", src):
            start = m.end()
            depth, i = 1, start
            while depth:
                depth += {"{": 1, "}": -1}.get(src[i], 0)
                i += 1
            members = parse_members(src[start : i - 1])
            if m.group(2):
                members = {**self.interfaces.get(m.group(2), {}), **members}
            self.interfaces[m.group(1)] = members
        for m in re.finditer(r"export type (\w+)\s*=\s*(.+?);", src, flags=re.S):
            self.aliases[m.group(1)] = " ".join(m.group(2).split())

    def keys(self, iface: str) -> set[str]:
        return set(self.interfaces[iface])

    def check(self, value: Any, type_expr: str, path: str = "$") -> list[str]:
        t = type_expr.strip()
        alts = _split_top(t, "|")
        if len(alts) > 1:
            errs_per_alt = [self.check(value, a, path) for a in alts]
            if any(not e for e in errs_per_alt):
                return []
            return [f"{path}: {value!r} does not match {t}"]
        m = re.match(r"^Array<(.+)>$", t, flags=re.S)
        if m:
            t = m.group(1).strip() + "[]" if not _split_top(m.group(1), "|")[1:] else f"({m.group(1)})[]"
        if t.startswith("(") and t.endswith(")[]"):
            if not isinstance(value, list):
                return [f"{path}: expected array ({t})"]
            return [e for i, v in enumerate(value) for e in self.check(v, t[1:-3], f"{path}[{i}]")]
        if t.endswith("[]"):
            if not isinstance(value, list):
                return [f"{path}: expected array ({t})"]
            return [e for i, v in enumerate(value) for e in self.check(v, t[:-2], f"{path}[{i}]")]
        if t.startswith("{"):
            return self._check_obj(value, parse_members(t[1:-1]), path)
        if t.startswith("'") or t.startswith('"'):
            return [] if value == t[1:-1] else [f"{path}: expected {t}, got {value!r}"]
        if t == "string":
            return [] if isinstance(value, str) else [f"{path}: expected string, got {value!r}"]
        if t == "number":
            ok = isinstance(value, (int, float)) and not isinstance(value, bool)
            return [] if ok else [f"{path}: expected number, got {value!r}"]
        if t == "boolean":
            return [] if isinstance(value, bool) else [f"{path}: expected boolean"]
        if t == "null":
            return [] if value is None else [f"{path}: expected null"]
        if t == "true":
            return [] if value is True else [f"{path}: expected true"]
        if t in self.interfaces:
            return self._check_obj(value, self.interfaces[t], path)
        if t in self.aliases:
            return self.check(value, self.aliases[t], path)
        m = re.match(r"^Record<string,\s*(.+)>$", t)
        if m:
            if not isinstance(value, dict):
                return [f"{path}: expected object"]
            return [e for k, v in value.items() for e in self.check(v, m.group(1), f"{path}.{k}")]
        return [f"{path}: unknown TS type {t!r}"]

    def _check_obj(self, value: Any, members: dict[str, tuple[str, bool]], path: str) -> list[str]:
        if not isinstance(value, dict):
            return [f"{path}: expected object, got {type(value).__name__}"]
        errs = []
        for k, (t, required) in members.items():
            if k not in value:
                if required:
                    errs.append(f"{path}: missing key {k!r}")
                continue
            errs += self.check(value[k], t, f"{path}.{k}")
        for k in value:
            if k not in members:
                errs.append(f"{path}: unexpected key {k!r}")
        return errs
