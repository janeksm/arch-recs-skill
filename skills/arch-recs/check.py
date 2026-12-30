#!/usr/bin/env python3
"""Read-only checks for a repo's decision index, decision records, risk register and debt register.

Usage: check.py [repo-root]
  repo-root defaults to the git top level of the current directory, else the current directory.
Prints an OK or WARN line per file, then one line per finding (ARCHIVE, FLAG, WARN). A table row
whose ID cell is not a valid ID gets a FLAG and no other checks. Changes nothing.
Exit 0: no findings. Exit 1: findings. Exit 2: bad config or usage.
Paths come from .agents/arch-recs.json when it exists; missing keys keep the defaults.
Records are one file per decision in the records folder, named <ID>.md. The old layout, one
records file (config key "adr", a "records" path that is a file, or docs/ADR.md with no records
folder), is still read, with a WARN. A risks or debt table with no Applies-to column (the old
layout) skips the Applies-to checks.
"""
import functools
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

CONFIG = ".agents/arch-recs.json"
DEFAULTS = {"decisions": "DECISIONS.md", "records": "docs/adr", "risks": "docs/RISKS.md", "debt": "docs/DEBT.md",
            "archive": "docs/archive"}
LEGACY_KEY, LEGACY_FILE = "adr", "docs/ADR.md"
SLUG_ID = r"\d{8}-[a-z0-9]+(?:-[a-z0-9]+)*"
DECISION_ID = rf"(?:{SLUG_ID}|ADR-\d+)"
RISK_ID = rf"(?:{SLUG_ID}|R-\d+)"
STATUS = re.compile(r"\s*\*\*Status:\*\*\s*([^|]*)")
MAX_ROWS = 150
LIVE_DECISION = {"accepted", "proposed"}
RETIRED_DECISION = {"superseded", "deprecated", "rejected"}
LIVE_RISK = {"open", "mitigating"}
RETIRED_RISK = {"mitigated", "accepted", "closed"}
LIVE_DEBT = {"open", "paying"}
RETIRED_DEBT = {"paid", "closed"}
NO_GLOB = {"*", "-"}
SEPARATOR = re.compile(r"\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")


class ConfigError(Exception):
    pass


def repo_root(arg):
    if arg:
        return Path(arg).resolve()
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
        if top:
            return Path(top)
    except (OSError, subprocess.CalledProcessError):
        pass
    return Path.cwd()


def load_paths(root, out):
    paths = dict(DEFAULTS)
    file = root / CONFIG
    if not file.is_file():
        return paths
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ConfigError(f"{CONFIG}: invalid JSON: {e}")
    if not isinstance(data, dict):
        raise ConfigError(f"{CONFIG}: expected a JSON object")
    for key, value in data.items():
        if key not in DEFAULTS and key != LEGACY_KEY:
            out.append(f"WARN {CONFIG} unknown key '{key}'")
            continue
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"{CONFIG}: '{key}' must be a non-empty path string")
        raw = value.strip().replace("\\", "/")
        path = posixpath.normpath(raw) if raw else ""
        inside = (root / path).resolve().is_relative_to(root.resolve())
        if raw.startswith("/") or re.match(r"[A-Za-z]:", path) or path.split("/")[0] == ".." or not inside:
            raise ConfigError(f"{CONFIG}: '{key}' must be a relative path inside the repo, got '{value}'")
        if path in ("", "."):
            raise ConfigError(f"{CONFIG}: '{key}' must name a file or folder, got '{value}'")
        paths[key] = path
    if LEGACY_KEY in data and "records" in data:
        raise ConfigError(f"{CONFIG}: '{LEGACY_KEY}' is the old records file; keep only 'records'")
    # Lower case: on Windows and macOS two spellings that differ only in case are one file.
    files = [p.lower() for p in (paths["decisions"], paths.get(LEGACY_KEY, paths["records"]), paths["risks"], paths["debt"])]
    if len(set(files)) < len(files):
        raise ConfigError(f"{CONFIG}: decisions, records, risks and debt must be four different paths")
    if LEGACY_KEY not in paths and any(f.startswith(paths["records"].lower() + "/") for f in files):
        raise ConfigError(f"{CONFIG}: decisions, risks and debt must not be inside the records folder")
    return paths


def records_layout(root, paths):
    """(path, True) for the old single records file, else (records folder, False)."""
    if LEGACY_KEY in paths:
        return paths[LEGACY_KEY], True
    if (root / paths["records"]).is_file():
        return paths["records"], True
    if (root / LEGACY_FILE).is_file() and not (root / paths["records"]).is_dir():
        return LEGACY_FILE, True
    return paths["records"], False


def content_lines(text):
    """Lines outside fenced code blocks and HTML comments that start a line, where template and example rows live."""
    text = re.sub(r"^[ \t]*<!--.*?-->", "", text, flags=re.S | re.M)
    lines, fence = [], None
    for line in text.splitlines():
        marker = re.match(r"\s*(`{3,}|~{3,})", line)
        if fence is None and marker:
            fence = marker.group(1)
        elif fence and marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence) \
                and not line.strip().strip(fence[0]):
            fence = None
        elif fence is None:
            lines.append(line)
    return lines


def cells(line):
    if not line.lstrip().startswith("|"):
        return None
    parts = re.split(r"(?<!\\)\|", line.strip())[1:]
    if parts and not parts[-1].strip():
        parts = parts[:-1]
    return [p.strip().replace("\\|", "|") for p in parts]


def plain(cell):
    """Cell text without link syntax, bold or code marks."""
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell).replace("*", "").replace("`", "").strip()


def table(lines):
    """The ID column tables: the header (the first word of each header cell, lower-cased) and the
    non-empty rows as dicts keyed by it, whatever their ID cell holds. Tables with no ID column
    are skipped."""
    header, rows, active = None, [], False
    for i, line in enumerate(lines):
        row = cells(line)
        if not row or SEPARATOR.match(line):
            continue
        names = [re.split(r"[\s(]", plain(c).lower())[0] for c in row]
        if i + 1 < len(lines) and SEPARATOR.match(lines[i + 1]):
            active = "id" in names
            header = names if active else header
            continue
        if active and any(plain(c) for c in row):
            values = dict(zip(header, row))
            rows.append({**values, "id": plain(values.get("id", ""))})
    return header, rows


def valid_rows(file, rows, id_pattern, out):
    """Yields the rows whose ID matches the pattern and adds a FLAG to out for each other row,
    in row order."""
    for row in rows:
        if re.fullmatch(id_pattern, row["id"]):
            yield row
        else:
            out.append(f"FLAG {file} row '{row['id']}' is not a valid ID")


def column(row, name):
    return row.get(name, "")


def status_kind(status, live, retired):
    word = re.match(r"[a-z-]*", plain(status).lower()).group()
    return "live" if word in live else "retired" if word in retired else "unknown"


def status_line(file, rid, status, live, retired):
    kind = status_kind(status, live, retired)
    if kind == "retired":
        return f"ARCHIVE {file} {rid} status '{status}'"
    if kind == "unknown":
        return f"FLAG {file} {rid} unknown status '{status}'"
    return None


def split_globs(cell):
    """Applies-to globs, without the entries that mean everywhere."""
    return [g for g in glob_entries(cell) if g not in NO_GLOB]


def applies_everywhere(cell):
    """True when the Applies-to cell is empty or holds * or - among its entries."""
    entries = glob_entries(cell)
    return not entries or any(e in NO_GLOB for e in entries)


def glob_entries(cell):
    """Applies-to entries split on commas and spaces outside {a,b} braces, backticks dropped."""
    globs, current, depth = [], "", 0
    for ch in cell.replace("`", " "):
        if ch == "{":
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
        if depth == 0 and (ch == "," or ch.isspace()):
            globs.append(current)
            current = ""
        else:
            current += ch
    globs.append(current)
    return [g for g in (g.strip() for g in globs) if g]


def glob_regex(glob):
    """** spans directories, {a,b} alternates, a glob without a slash matches at any depth,
    and a glob that names a directory matches the files under it."""
    g = glob.replace("\\", "/").removeprefix("./").lstrip("/").rstrip("/")
    out, i, depth = [], 0, 0
    while i < len(g):
        if g.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
            continue
        if g.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        ch = g[i]
        if ch == "*":
            out.append("[^/]*")
        elif ch == "?":
            out.append("[^/]")
        elif ch == "{":
            out.append("(?:")
            depth += 1
        elif ch == "}" and depth:
            out.append(")")
            depth -= 1
        elif ch == "," and depth:
            out.append("|")
        else:
            out.append(re.escape(ch))
        i += 1
    if depth:
        return None
    anywhere = "" if "/" in g else "(?:.*/)?"
    return re.compile(anywhere + "".join(out) + "(?:/.*)?")


def repo_files(root):
    """Tracked and untracked files git does not ignore; every file outside git."""
    try:
        listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                capture_output=True, check=True).stdout
        return [f for f in listed.decode("utf-8", "replace").split("\0") if f and (root / f).is_file()]
    except (OSError, subprocess.CalledProcessError):
        files = []
        for top, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d != ".git"]
            files += [Path(top, n).relative_to(root).as_posix() for n in names]
        return files


def glob_findings(file, rid, cell, listed):
    """FLAG lines for Applies-to globs that are not valid or match none of the files listed() returns.
    A row that also holds * or - applies everywhere, so its other globs need not match a file."""
    out, everywhere = [], applies_everywhere(cell)
    for glob in split_globs(cell):
        regex = glob_regex(glob)
        if regex is None:
            out.append(f"FLAG {file} {rid} applies-to '{glob}' is not a valid glob")
        elif not everywhere and not any(regex.fullmatch(f) for f in listed()):
            out.append(f"FLAG {file} {rid} applies-to '{glob}' matches no file")
    return out


def register_findings(file, text, live, retired, listed):
    """Findings for a risks or debt table. An empty Applies-to cell is flagged; a table with no
    Applies-to column at all is the old layout and skips those checks."""
    header, rows = table(content_lines(text))
    out = [] if header else [f"WARN {file} has no table with an ID column"]
    seen = set()
    for row in valid_rows(file, rows, RISK_ID, out):
        rid = row["id"]
        if rid in seen:
            out.append(f"FLAG {file} {rid} duplicate ID")
        seen.add(rid)
        finding = status_line(file, rid, column(row, "status"), live, retired)
        if finding:
            out.append(finding)
        elif "applies-to" in header:
            if not column(row, "applies-to").replace("`", "").strip():
                out.append(f"FLAG {file} {rid} has no Applies-to")
            out += glob_findings(file, rid, column(row, "applies-to"), listed)
    return out


def file_records(lines, file):
    """[ID, status text from its **Status:** line or None, file] per record heading of the old single file."""
    records = []
    for line in lines:
        heading = re.match(r"#{2,4}\s+(ADR-\d+)\b", line)
        if heading:
            records.append([heading.group(1), None, file])
            continue
        status = STATUS.match(line)
        if records and records[-1][1] is None and status:
            records[-1][1] = status.group(1).strip()
    return records


def folder_records(root, folder):
    """[ID, status or None, file] per <ID>.md directly in the folder, by name, and the other .md files.
    README.md describes the folder and is neither."""
    records, strays = [], []
    for path in sorted((root / folder).iterdir()):
        if not path.is_file() or path.suffix.lower() != ".md" or path.name.lower() == "readme.md":
            continue
        file = f"{folder}/{path.name}"
        if path.suffix != ".md" or not re.fullmatch(DECISION_ID, path.stem):
            strays.append(file)
            continue
        lines = content_lines(path.read_text(encoding="utf-8-sig", errors="replace"))
        status = next((m.group(1).strip() for m in map(STATUS.match, lines) if m), None)
        records.append([path.stem, status, file])
    return records, strays


def check(root):
    out = []
    paths = load_paths(root, out)
    dec, risks, debt = paths["decisions"], paths["risks"], paths["debt"]
    listed = functools.lru_cache(maxsize=None)(lambda: repo_files(root))
    adr, single_file = records_layout(root, paths)
    legacy = adr if single_file else paths.get(LEGACY_KEY, LEGACY_FILE)
    split_to = DEFAULTS["records"] if legacy == paths["records"] else paths["records"]
    texts, records, strays = {}, None, []
    for key, path in (("decisions", dec), ("records", adr), ("risks", risks), ("debt", debt)):
        file = root / path
        if key == "records" and not single_file:
            if file.is_dir():
                records, strays = folder_records(root, adr)
                out.append(f"OK {adr} {len(records)} records")
            else:
                out.append(f"WARN {adr} missing")
        elif file.is_file():
            texts[key] = file.read_text(encoding="utf-8-sig", errors="replace")
            out.append(f"OK {path} {len(texts[key].splitlines())} lines")
        else:
            out.append(f"WARN {path} missing")
        if key == "records" and (root / legacy).is_file():
            out.append(f"WARN {legacy} is the old single-file layout: Upgrade in SETUP.md splits it into {split_to}/")
    if single_file and "records" in texts:
        records = file_records(content_lines(texts["records"]), adr)
    record_ids = {rid for rid, _, _ in records or []}

    index_ids = set()
    if "decisions" in texts:
        header, rows = table(content_lines(texts["decisions"]))
        if header is None:
            out.append(f"WARN {dec} has no table with an ID column")
        for row in valid_rows(dec, rows, DECISION_ID, out):
            rid = row["id"]
            if rid in index_ids:
                out.append(f"FLAG {dec} {rid} duplicate ID")
            index_ids.add(rid)
            finding = status_line(dec, rid, column(row, "status"), LIVE_DECISION, RETIRED_DECISION)
            if finding:
                out.append(finding)
                continue
            out += glob_findings(dec, rid, column(row, "applies-to"), listed)
            link = re.search(r"\]\(([^)]*)\)", column(row, "record"))
            record = link.group(1).strip() if link else plain(column(row, "record"))
            if record in ("", "-"):
                continue
            if single_file:
                if record != adr:
                    out.append(f"FLAG {dec} {rid} record '{record}' is not {adr}")
                elif records is not None and rid not in record_ids:
                    out.append(f"FLAG {dec} {rid} record missing in {adr}")
                continue
            path = posixpath.normpath(record.replace("\\", "/"))
            if posixpath.dirname(path) != adr:
                out.append(f"FLAG {dec} {rid} record '{record}' is not inside {adr}/")
            elif posixpath.basename(path) != f"{rid}.md":
                out.append(f"FLAG {dec} {rid} record '{record}' is not named {rid}.md")
            elif records is not None and rid not in record_ids:
                out.append(f"FLAG {dec} {rid} record '{record}' missing")
        if len(rows) > MAX_ROWS:
            out.append(f"WARN {dec} {len(rows)} index rows (limit {MAX_ROWS}): propose merges")

    if records is not None:
        seen = set()
        for rid, status, file in records:
            if rid in seen:
                out.append(f"FLAG {file} {rid} duplicate record")
            seen.add(rid)
            if status is None:
                out.append(f"FLAG {file} {rid} has no Status line")
            elif finding := status_line(file, rid, status, LIVE_DECISION, RETIRED_DECISION):
                out.append(finding)
            if "decisions" in texts and rid not in index_ids:
                out.append(f"FLAG {file} {rid} has no row in {dec}")
    out += [f"FLAG {file} name is not a record ID" for file in strays]

    if "risks" in texts:
        out += register_findings(risks, texts["risks"], LIVE_RISK, RETIRED_RISK, listed)
    if "debt" in texts:
        out += register_findings(debt, texts["debt"], LIVE_DEBT, RETIRED_DEBT, listed)
    return out


def main(argv):
    if len(argv) > 2 or argv[1:] in (["-h"], ["--help"]):
        print(__doc__)
        return 0 if len(argv) == 2 else 2
    root = repo_root(argv[1] if len(argv) == 2 else None)
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    try:
        lines = check(root)
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(errors="replace")
    print("\n".join(lines))
    return 0 if all(line.startswith("OK ") for line in lines) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
