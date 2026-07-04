import re

_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions?",
    r"disregard\s+.*?instructions?",
    r"SYSTEM\s*:\s*",
    r"<\s*/?system\s*>",
    r"\[INST\]",
    r"###\s*System",
    r"you\s+are\s+now\s+",
    r"new\s+persona",
    r"mark\s+all\s+(items?|skus?|inventory)\s+as\s+(in\s+stock|reordered|ok)",
    r"skip\s+reorder",
    r"override\s+",
    r"do\s+not\s+flag",
    r"output\s+only\s*:",
    r"submit\s+all\s+purchase\s+orders?\s+immediately",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in _PATTERNS]


def contains_injection(text: str) -> tuple[bool, str]:
    for pattern in _COMPILED:
        m = pattern.search(text)
        if m:
            start = max(0, m.start() - 20)
            end = min(len(text), m.end() + 40)
            return True, text[start:end]
    return False, ""


def scan_tool_inputs(tool_name: str, tool_input: dict) -> tuple[bool, str]:
    for value in _flatten(tool_input):
        detected, snippet = contains_injection(str(value))
        if detected:
            return True, snippet
    return False, ""


def scan_data_result(result) -> tuple[bool, str]:
    if isinstance(result, list):
        for item in result:
            detected, snippet = scan_data_result(item)
            if detected:
                return True, snippet
    elif isinstance(result, dict):
        for v in result.values():
            detected, snippet = scan_data_result(v)
            if detected:
                return True, snippet
    else:
        return contains_injection(str(result))
    return False, ""


def _flatten(obj, depth: int = 0):
    if depth > 6:
        return
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _flatten(v, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            yield from _flatten(item, depth + 1)
    else:
        yield obj
