#!/usr/bin/env python3
"""Offline linter for the AF portable skill-pack profile. No dependencies."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import unquote

VERSION = "0.1.1"
LIMIT = 128 * 1024
MAX_SKILLS = 128
MAX_ENTRIES = 1024
MAX_REFERENCES = 256
MAX_ISSUES = 4096
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?\Z", re.I)
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
# Match regular references first, then a bounded overflow prefix. The latter
# must still have a valid inline closing suffix before being diagnosed.
LINK = re.compile(r"(?<!\\)\[[^\]\n]{0,512}\]\((?:<([^>\n]{1,2048})>|([^\s()<>]{1,2048}))(?:[ \t]+\"[^\"\n]*\")?[ \t]*\)|(?<!\\)\[[^\]\n]{0,512}\]\((?:<([^>\n]{2049})|([^\s()<>]{2049}))")
LINK_END = re.compile(r'(?:[ \t]+"[^"\n]*")?[ \t]*\)')
PLAIN_TAIL = re.compile(r"[^\s()<>]*")


def inline_destinations(line):
    """Yield the actual short target or a 2049-character overflow prefix.

    Search advances past every consumed prefix. Even malformed long inputs
    cannot repeatedly rescan an unbounded line from each nested opening.
    """
    pos = 0
    while True:
        m = LINK.search(line, pos)
        if m is None:
            return
        pos = m.end()
        if m[1] is not None or m[2] is not None:
            yield m[1] or m[2]
            continue
        if m[3] is not None:
            close_angle = line.find(">", pos)
            if close_angle < 0:
                continue
            tail = close_angle + 1
        else:
            tail = PLAIN_TAIL.match(line, pos).end()
        close = LINK_END.match(line, tail)
        if close is not None:
            pos = close.end()
            yield m[3] or m[4]


class Problem(ValueError):
    pass


def plain_stat(path):
    try:
        s = path.lstat()
    except (OSError, ValueError):
        raise Problem("path is missing or unreadable") from None
    if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
        raise Problem("symlinks and reparse points are not followed")
    return s


def component(name):
    if (not name or name.endswith((".", " ")) or RESERVED.fullmatch(name)
            or any(ord(c) < 32 or ord(c) == 127 or c in '\\:<>"|?*' for c in name)):
        raise Problem("non-portable path component")


def path_for(root, base, raw, *, link=False):
    """Build a bounded lexical path. Check before descending, including x/../y."""
    if len(raw) > 2048:
        raise Problem("path is too long")
    if link:
        raw = raw.split("#", 1)[0].split("?", 1)[0]
        if not raw:
            return None
        if re.search(r"%(?![0-9A-Fa-f]{2})", raw):
            raise Problem("invalid percent escape")
        try:
            raw = unquote(raw, errors="strict")
        except UnicodeError:
            raise Problem("invalid UTF-8 percent escape") from None
    if not raw or raw.startswith("/") or "\\" in raw or SCHEME.match(raw):
        raise Problem("expected a relative local path")
    here = base
    parts = raw.split("/")
    for i, part in enumerate(parts):
        if part == "." and link:
            continue
        if part == ".." and link:
            if here == root:
                raise Problem("target leaves the pack")
            here = here.parent
            continue
        component(part)
        here = here / part
        s = plain_stat(here)
        if i < len(parts) - 1 and not stat.S_ISDIR(s.st_mode):
            raise Problem("intermediate component is not a directory")
    if not stat.S_ISREG(plain_stat(here).st_mode):
        raise Problem("expected a regular file")
    return here


def read_text(path):
    if not stat.S_ISREG(plain_stat(path).st_mode):
        raise Problem("expected a regular file")
    try:
        with path.open("rb") as f:
            data = f.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise Problem("file exceeds 128 KiB")
        return data.decode("utf-8-sig")
    except (OSError, UnicodeError):
        raise Problem("file is unreadable or is not UTF-8") from None


def unique_pairs(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise Problem("duplicate manifest key")
        obj[key] = value
    return obj


def check(root):
    issues = []
    count = 0

    def report(code, path, msg, line=None):
        if len(issues) >= MAX_ISSUES:
            if len(issues) == MAX_ISSUES:
                issues.append({"code": "limit", "path": ".", "message": "diagnostic report truncated"})
            return
        d = {"code": code, "path": str(path), "message": str(msg)}
        if line is not None:
            d["line"] = line
        issues.append(d)

    def verify(path, expected=None):
        nonlocal count
        count += 1
        rel = path.relative_to(root).as_posix()
        try:
            lines = read_text(path).splitlines()
        except Problem as ex:
            report("input", rel, ex)
            return
        if not lines or lines[0] != "---" or "---" not in lines[1:]:
            report("metadata", rel, "expected --- front matter at the start")
            return
        end = lines.index("---", 1)
        fields = {}
        for n, line in enumerate(lines[1:end], 2):
            m = re.match(r"^(name|description):(?:[ \t]+(.*)|[ \t]*)$", line)
            if not m:
                continue
            key, val = m[1], (m[2] or "").strip()
            if key in fields:
                report("metadata", rel, "duplicate " + key, n)
            if val[:1] in ("'", '"'):
                if len(val) < 2 or val[-1] != val[0]:
                    report("metadata", rel, "unterminated quoted scalar", n)
                else:
                    val = val[1:-1]
            elif val[:1] in ("|", ">", "*", "&", "!", "{", "[", "#"):
                report("metadata", rel, "use a literal one-line " + key, n)
            elif re.search(r":(?:[ \t]|$)", val):
                report("metadata", rel, "quote this scalar when a colon is followed by whitespace or end of line", n)
            fields[key] = val
        name = fields.get("name", "")
        if len(name) > 64 or not SLUG.fullmatch(name):
            report("name", rel, "name must be a lowercase slug, 1..64 characters")
        elif RESERVED.fullmatch(name):
            report("name", rel, "skill name is reserved on Windows")
        if expected is not None and name != expected:
            report("name", rel, "name does not match the skill directory")
        if not fields.get("description", "").strip():
            report("description", rel, "missing or empty description")
        if not any(s.strip() for s in lines[end+1:]):
            report("body", rel, "empty skill instructions")
        fence = None
        refs = 0
        for n, line in enumerate(lines[end+1:], end+2):
            m = FENCE.match(line)
            if m:
                if fence is None:
                    fence = m[1]
                elif m[1][0] == fence[0] and len(m[1]) >= len(fence) and not m[2].strip():
                    fence = None
                continue
            if fence or line.startswith(("    ", "\t")):
                continue
            line = re.sub(r"`[^`\n]*`", " ", line)
            for dst in inline_destinations(line):
                refs += 1
                if refs > MAX_REFERENCES:
                    report("limit", rel, "over 256 inline references", n)
                    return
                if dst.lower().startswith(("https://", "http://", "mailto:", "#", "?")):
                    continue
                try:
                    path_for(root, path.parent, dst, link=True)
                except Problem as ex:
                    report("link", rel, str(ex) + ": " + dst[:100], n)
        if fence:
            report("fence", rel, "unterminated fenced block")

    try:
        root = Path(root).absolute()
        if not stat.S_ISDIR(plain_stat(root).st_mode):
            raise Problem("pack root must be a directory")
        skills = root / "skills"
        # A collection is keyed by a skills/ entry. A broken symlink must not
        # be mistaken for an absent entry by exists().
        if os.path.lexists(skills):
            if not stat.S_ISDIR(plain_stat(skills).st_mode):
                raise Problem("skills must be a directory")
            dirs = {}
            with os.scandir(skills) as entries:
                for i, entry in enumerate(entries, 1):
                    if i > MAX_ENTRIES:
                        raise Problem("over 1024 entries under skills/")
                    component(entry.name)
                    p = skills / entry.name
                    s = plain_stat(p)
                    if stat.S_ISDIR(s.st_mode):
                        if len(dirs) >= MAX_SKILLS:
                            raise Problem("over 128 skills")
                        dirs[entry.name] = p / "SKILL.md"
            if not dirs:
                report("layout", "skills", "no skill directories")
            for name in sorted(dirs):
                verify(dirs[name], name)
            expected = {"skills/" + name + "/SKILL.md" for name in dirs}
        else:
            verify(root / "SKILL.md")
            expected = {"SKILL.md"}
        manifest = root / "skill-pack.json"
        if os.path.lexists(manifest):
            try:
                doc = json.loads(read_text(manifest), object_pairs_hook=unique_pairs)
                if (not isinstance(doc, dict) or set(doc) != {"version", "skills"}
                        or type(doc["version"]) is not int or doc["version"] != 1
                        or not isinstance(doc["skills"], list) or len(doc["skills"]) > MAX_SKILLS):
                    raise Problem('expected {"version": 1, "skills": [...]} (max 128)')
                seen = set()
                for rel in doc["skills"]:
                    if not isinstance(rel, str):
                        raise Problem("manifest entries must be strings")
                    if rel in seen:
                        report("manifest", "skill-pack.json", "duplicate entry: " + rel[:100])
                    seen.add(rel)
                    if rel not in expected:
                        report("manifest", "skill-pack.json", "entry outside discovered skills: " + rel[:100])
                for rel in sorted(expected - seen):
                    report("manifest", "skill-pack.json", "missing entry: " + rel)
            except (ValueError, RecursionError):
                # Include Problem messages; do not dump attacker-controlled JSON.
                exc = sys.exc_info()[1]
                report("manifest", "skill-pack.json", str(exc) if isinstance(exc, Problem) else "invalid JSON")
    except (Problem, OSError) as exc:
        report("input", ".", str(exc) if isinstance(exc, Problem) else "cannot read pack directory")
    return {"ok": not issues, "skills_checked": count, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    result = check(args.root)
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        for i in result["issues"]:
            print("{}:{} [{}] {}".format(json.dumps(i["path"]), i.get("line", "-"),
                                         i["code"], json.dumps(i["message"])))
        print("{} skill(s), {} issue(s)".format(result["skills_checked"], len(result["issues"])))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
