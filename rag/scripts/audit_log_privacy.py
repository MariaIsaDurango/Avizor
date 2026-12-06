"""Static source audit of potentially sensitive logging calls; no runtime log access.

Findings are review candidates, not proof of data exposure. No source lines,
secrets, input values, or production logs are included in output.
"""

import argparse
import ast
import json
from pathlib import Path

LOGGER_METHODS = {
    "debug",
    "info",
    "warning",
    "warn",
    "error",
    "exception",
    "critical",
    "log",
}
SENSITIVE_NAMES = {
    "text",
    "message",
    "body",
    "payload",
    "content",
    "phone",
    "email",
    "token",
    "password",
    "authorization",
    "api_key",
    "response",
    "url",
    "exception",
    "exc",
    "headers",
    "raw",
    "ocr",
    "sms",
}


def audit_file(path: Path, root: Path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeError) as exc:
        return [
            {
                "file": str(path.relative_to(root)),
                "line": 0,
                "rule": "parse_error",
                "kind": type(exc).__name__,
            }
        ]
    findings = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if not isinstance(fn, ast.Attribute) or fn.attr not in LOGGER_METHODS:
            continue
        if not isinstance(fn.value, ast.Name) or fn.value.id not in {
            "logger",
            "logging",
            "log",
        }:
            continue
        # Avoid dumping literals / raw source. Flag variable references for manual inspection.
        references = {
            child.id.lower()
            for arg in [*node.args, *(kw.value for kw in node.keywords)]
            for child in ast.walk(arg)
            if isinstance(child, ast.Name)
        }
        risky = sorted(
            name for name in references if any(term in name for term in SENSITIVE_NAMES)
        )
        if risky:
            findings.append(
                {
                    "file": str(path.relative_to(root)),
                    "line": node.lineno,
                    "rule": "potential_sensitive_log_argument",
                    "variable_categories": sorted(
                        {
                            term
                            for name in risky
                            for term in SENSITIVE_NAMES
                            if term in name
                        }
                    ),
                }
            )
    return findings


def audit_tree(root: Path):
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError("Source directory missing")
    files = sorted(
        path
        for path in root.rglob("*.py")
        if not any(part in {".venv", "__pycache__", ".git"} for part in path.parts)
    )
    findings = [item for path in files for item in audit_file(path, root)]
    return {
        "status": "static_triage_not_privacy_certification",
        "python_files_scanned": len(files),
        "findings": findings,
        "limitations": [
            "Does not inspect runtime logs, external providers, infrastructure, middleware, or subprocess logs",
            "Dynamic logging and sensitive literals may be missed; findings can include false positives",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_tree(args.root)
    report = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        if args.output.exists():
            parser.error("Refusing to overwrite existing report")
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
