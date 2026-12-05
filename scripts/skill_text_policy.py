#!/usr/bin/env python3
"""process wording / internal version policy shared by package-skill and consistency checks."""
from __future__ import annotations

import re

CORE_PROCESS_WORDS = (
    "踩过",
    "事故",
    "上一版",
    "那一轮",
    "复核第二轮",
    "回归夹具",
    "病灶",
    "止血",
    r"均分\s*\d",
    r"没过\s*\d+\s*分",
    r"(?:提交|commit) [0-9a-f]{7}\b",
)

PROCESS_WORDS = CORE_PROCESS_WORDS + (r"P[012]-\d+",)
DOC_ONLY_PROCESS_WORDS = ("实测",)

INTERNAL_VERSION = (
    r"(?<![\w@./\-])v?[1-3]\.\d+\.(?:\d+|x)(?![\w.])",
    r"(?<![\w@./\-])v[1-3]\.\d+(?![\w.])",
)

VERSION_OK_NEAR = (
    "perfect-freehand",
    "opentype.js",
    "shaders@",
    "SC 1.4.3",
    "OFL-1.1",
    "CC BY",
    "Apache-2.0",
    "GPL-3.0",
)

_PROCESS_RE = re.compile("|".join(PROCESS_WORDS))
_DOC_PROCESS_RE = re.compile("|".join(DOC_ONLY_PROCESS_WORDS))
_VERSION_RE = re.compile("|".join(INTERNAL_VERSION))

PACKAGE_BANNED_RE = re.compile(
    "|".join(
        CORE_PROCESS_WORDS
        + (
            r"P2-\d+",
            r"(?<![\w@./\-])v?[23]\.\d+\.(?:\d+|x)(?![\w.])",
            r"(?<![\w@./\-])v[23]\.\d+(?![\w.])",
        )
    )
)

PACKAGE_LINE_ALLOW = (
    "perfect-freehand",
    "opentype.js",
    "shaders@",
    "SC 1.4.3",
    "OFL-1.1",
    "CC BY",
    "GPL-3.0",
    "Apache-2.0",
    "package.json",
    "remotion",
    "Serif2.003",
    "1.522",
    "v2.0",
    "validate-skill-consistency.py",
    "package-skill.py",
    "skill_text_policy.py",
    "manifest.json",
    "test_process_words.py",
)


def process_word_hits(text: str, *, include_doc_words: bool = False) -> list[str]:
    """返回 `行号: 片段` 列表；空列表 = 干净。"""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        m = _PROCESS_RE.search(line)
        if m:
            hits.append(f"{n}: 过程词「{m.group(0)}」")
        if include_doc_words:
            dm = _DOC_PROCESS_RE.search(line)
            if dm:
                hits.append(f"{n}: 过程词「{dm.group(0)}」")
        for v in _VERSION_RE.finditer(line):
            if not any(ok in line for ok in VERSION_OK_NEAR):
                hits.append(f"{n}: 内部版本号「{v.group(0).strip()}」")
    return hits
