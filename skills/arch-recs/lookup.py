#!/usr/bin/env python3
"""List the decision rules, risks and debt rows that apply to the files a plan may touch.

Usage: lookup.py [--root DIR] PATH...
  PATH is a file, a folder or a glob, one per argument; "-" reads paths from stdin, one per line.
  Relative paths are read from the repo root; one that names no repo file from there but does
  from the current directory is read from the current directory. /c/... counts as C:/... when
  the repo is on a Windows drive. DIR defaults to the git top level of the current directory,
  else the current directory.
Prints a FOR line per input, then RULE lines (live decisions; Proposed ones marked not binding),
RISK lines and DEBT lines whose Applies-to matches an input or applies everywhere, then WARN
lines. A path that matches no repo file also gets the rows for files under it. It matches
names against the repo file list only: it never opens the given paths, and it reads only the
decision, risk and debt files. Exit 0 when it ran, whatever it found. Exit 2: bad usage or
bad config.
"""
import importlib.util
import itertools
import os
import posixpath
import re
import sys
from pathlib import Path

GLOB_CHARS = "*?{"


def load_check():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("arch_recs_check", Path(__file__).with_name("check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load_check()


def parse_args(argv):
    root, inputs, any_path = None, [], False
    args = iter(argv[1:])
    for arg in args:
        if arg in ("-h", "--help"):
            raise SystemExit(print(__doc__) or 0)
        if arg == "--root":
            root = next(args, None)
            if not root:
                raise ValueError("--root needs a folder")
        elif arg == "-":
            any_path = True
            inputs += [line.strip() for line in sys.stdin.read().splitlines() if line.strip()]
        elif arg.startswith("-"):
            raise ValueError(f"unknown option '{arg}'")
        else:
            any_path = True
            inputs.append(arg)
    if not any_path:
        raise ValueError("give at least one path, or - to read paths from stdin")
    return root, inputs


def relative(raw, roots):
    """The repo-relative form of a path written from the repo root or as an absolute path, or None
    when it is outside the repo. Pure string work: the path itself is never touched."""
    path = raw.replace("\\", "/")
    msys = re.match(r"/([A-Za-z])(/.*)?$", path)
    if msys and re.match(r"[A-Za-z]:$", roots[0].drive):
        # Git Bash converts /c/... arguments to C:/..., but not paths piped in on stdin.
        path = f"{msys.group(1)}:{msys.group(2) or '/'}"
    if re.match(r"[A-Za-z]:/", path) or path.startswith("/"):
        for top in roots:
            try:
                path = Path(os.path.normpath(path)).relative_to(top).as_posix()
                break
            except ValueError:
                continue
        else:
            return None
    path = posixpath.normpath(path)
    return None if path == ".." or path.startswith("../") else path


class Repo:
    def __init__(self, root):
        self.files = check.repo_files(root)
        self.file_set = set(self.files)
        self.dirs = {posixpath.dirname(f) for f in self.files}
        for d in list(self.dirs):
            while d:
                d = posixpath.dirname(d)
                self.dirs.add(d)
        self.by_lower = {p.lower(): p for p in self.file_set | self.dirs}

    def spelled(self, path):
        """The path with each part in the repo's spelling when only the case differs."""
        parts = path.split("/")
        for i in range(len(parts), 0, -1):
            head = "/".join(parts[:i])
            if head in self.file_set or head in self.dirs:
                return path
            known = self.by_lower.get(head.lower())
            if known:
                return "/".join([known] + parts[i:])
        return path

    def known(self, path):
        return path in self.file_set or path in self.dirs

    def expand(self, glob):
        """Repo files the glob matches, ignoring case."""
        regex = check.glob_regex(glob)
        regex = regex and re.compile(regex.pattern, re.I)
        return [f for f in self.files if regex and regex.fullmatch(f)]

    def found(self, path, glob):
        return bool(self.expand(path)) if glob else self.known(self.spelled(path))

    def under(self, folder):
        return self.files if folder == "." else [f for f in self.files if f.startswith(folder + "/")]


def read_input(raw, roots, repo, cwd):
    """(FOR line, (names to match, folder a new path may hold or None)) for one input, or
    (WARN line, None) for a path outside the repo. cwd is the repo-relative current folder, or
    None outside the repo: a relative path that names no repo file from the root is tried from it."""
    path = raw.strip()
    tail = re.sub(r"(?::\d+){1,2}$", "", path)
    if tail and not re.fullmatch(r"[A-Za-z]", tail):
        path = tail
    typed, path = path, relative(path, roots)
    glob = any(c in typed for c in GLOB_CHARS)
    absolute = re.match(r"[A-Za-z]:[\\/]|[\\/]", typed)
    note = ""
    if not absolute and cwd not in (None, ".") and not (path == "." or path and repo.found(path, glob)):
        here = relative(posixpath.join(cwd, typed.replace("\\", "/")), roots)
        if here and repo.found(here, glob):
            path, note = here, " (from cwd)"
    if path is None:
        return f"WARN outside repo: {raw}", None
    if glob:
        path = repo.spelled(path)
        names = repo.expand(path)
        fixed = "/".join(itertools.takewhile(lambda p: not any(c in p for c in GLOB_CHARS), path.split("/")))
        # A glob that matches no file yet is matched by name like a new file, and by its folder.
        target = (names, None) if names else ([path], fixed or None)
        return f"FOR {path} (glob, {len(names)} files){note} <- {raw}", target
    path = path if path == "." else repo.spelled(path)
    if path in repo.file_set:
        return f"FOR {path}{note} <- {raw}", ([path], None)
    if path == "." or path in repo.dirs:
        return f"FOR {path} (folder){note} <- {raw}", (repo.under(path), None)
    return f"FOR {path} (new) <- {raw}", ([path], path)


def under_folder(glob, folder):
    """True when a file inside the folder could match the glob: the glob's leading parts match the
    folder. A glob without a slash names files at any depth and gives False here."""
    parts, depth = glob.replace("\\", "/").removeprefix("./").strip("/").split("/"), folder.count("/") + 1
    star = next((i for i, p in enumerate(parts) if "**" in p), None)
    if star is not None and star < depth:
        head = parts[:star + 1]
    elif len(parts) > depth:
        head = parts[:depth]
    else:
        return False
    regex = check.glob_regex("/".join(head))
    return regex is None or bool(regex.fullmatch(folder))


def matcher(cell):
    """None when the row applies everywhere (Applies-to empty, or * or - among its entries), else a
    test on one input's (names, folder). A glob that is not valid matches anything: the row is
    listed when unsure."""
    if check.applies_everywhere(cell):
        return None
    globs = check.split_globs(cell)
    regexes = [check.glob_regex(g) for g in globs]
    if None in regexes:
        return lambda target: True
    return lambda target: (any(r.fullmatch(n) for r in regexes for n in target[0])
                           or bool(target[1]) and any(under_folder(g, target[1]) for g in globs))


def record_cell(cell):
    link = re.search(r"\]\(([^)]*)\)", cell)
    record = link.group(1).strip() if link else check.plain(cell)
    return record or "-"


def section(kind, path, text, live, retired, text_column, inputs, matched, warns):
    """Lines for the live rows of one table that apply to the inputs; adds the inputs they hit to matched."""
    header, rows = check.table(check.content_lines(text))
    if header is None:
        warns.append(f"WARN {path} has no table with an ID column")
        return []
    no_column = "applies-to" not in header
    if no_column:
        warns.append(f"WARN {path} has no Applies-to column; all live rows listed")
    out = []
    for row in rows:
        status = check.plain(check.column(row, "status"))
        if check.status_kind(status, live, retired) == "retired":
            continue
        test = None if no_column else matcher(check.column(row, "applies-to"))
        hits = [i for i, target in enumerate(inputs) if test and target is not None and test(target)]
        if test and not hits:
            continue
        matched.update(hits)
        if kind == "RULE" and re.match(r"proposed\b", status.lower()):
            status += " (not binding)"
        line = f"{kind} {row['id']} {status} | {check.column(row, text_column)}"
        out.append(line + f" | {record_cell(check.column(row, 'record'))}" if kind == "RULE" else line)
    return out


def lookup(root, raws, roots):
    """Output lines; roots are the spellings of the repo root that absolute inputs may start with."""
    warns = []
    paths = check.load_paths(root, warns)
    repo = Repo(root)
    cwd = relative(os.getcwd(), roots) or relative(str(Path.cwd().resolve()), roots)
    lines, inputs, matched = [], [], set()
    for raw in raws:
        line, target = read_input(raw, roots, repo, cwd)
        lines.append(line)
        inputs.append(target)
    tables = (("RULE", "decisions", check.LIVE_DECISION, check.RETIRED_DECISION, "rule"),
              ("RISK", "risks", check.LIVE_RISK, check.RETIRED_RISK, "risk"),
              ("DEBT", "debt", check.LIVE_DEBT, check.RETIRED_DEBT, "debt"))
    for kind, key, live, retired, text_column in tables:
        file = root / paths[key]
        if not file.is_file():
            warns.append(f"WARN {paths[key]} missing")
            continue
        text = file.read_text(encoding="utf-8-sig", errors="replace")
        lines += section(kind, paths[key], text, live, retired, text_column, inputs, matched, warns)
    warns += [f"WARN no match: {raw}" for i, raw in enumerate(raws) if inputs[i] is not None and i not in matched]
    return lines + warns


def main(argv):
    try:
        root_arg, raws = parse_args(argv)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    root = check.repo_root(root_arg)
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    try:
        typed = Path(os.path.abspath(root_arg)) if root_arg else root
        lines = lookup(root, raws, [root] if typed == root else [root, typed])
    except check.ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(errors="replace")
    if lines:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
