#!/usr/bin/env python3
"""Build an evidence-linked revision of existing UTF-8 manuscript files from exact spans."""
import argparse
from contextlib import suppress
import difflib
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path


class RevisionConflict(ValueError):
    pass


def rooted(root, name):
    path = Path(name)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError(f"Expected a relative path inside the packet: {name}")
    resolved = (root / path).resolve(strict=True)
    if root not in resolved.parents or not resolved.is_file():
        raise ValueError(f"Not a file inside the packet: {name}")
    return resolved


def frozen(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise RevisionConflict(f"Version changed: {path.name}. Re-read the current span and its evidence.")
    return data


def preview(root, plan):
    if plan.get("version") != 1:
        raise ValueError("Expected revision plan version 1")
    sources = plan["sources"]
    targets = plan["targets"]
    if not isinstance(sources, dict) or not sources or not isinstance(targets, list) or not targets:
        raise ValueError("Specify the evidence sources and at least one target")
    for key, source in sources.items():
        if not key.strip() or not source["locator"].strip():
            raise ValueError("Each source needs an ID and a passage, page, table or decision locator")
        frozen(rooted(root, source["path"]), source["sha256"])

    candidates = {}
    seen = set()
    for target in targets:
        name = target["path"]
        path = rooted(root, name)
        stat = path.stat()
        identity = (stat.st_dev, stat.st_ino)
        if identity in seen:
            raise ValueError(f"Duplicate target: {name}")
        seen.add(identity)
        before = frozen(path, target["base_sha256"]).decode("utf-8")
        if not isinstance(target["edits"], list) or not target["edits"]:
            raise ValueError(f"No edits in {name}")
        spans = []
        for edit in target["edits"]:
            old, new = edit["old"], edit["new"]
            refs = edit["source_ids"]
            if not isinstance(refs, list) or not refs or any(ref not in sources for ref in refs):
                raise ValueError(f"Missing or unknown source ID in {name}")
            if not isinstance(old, str) or not old or not isinstance(new, str) or old == new:
                raise ValueError(f"Each edit needs a nonempty original and a changed replacement in {name}")
            start = before.find(old)
            if start < 0 or before.find(old, start + 1) >= 0:
                raise RevisionConflict(f"Original span is missing or ambiguous in {name}; include unique context")
            spans.append((start, start + len(old), new))
        spans.sort()
        chunks = []
        last = 0
        for start, end, new in spans:
            if start < last:
                raise RevisionConflict(f"Overlapping edits in {name}")
            chunks.extend((before[last:start], new))
            last = end
        chunks.append(before[last:])
        candidates[name] = (before, "".join(chunks))
    return candidates


def write_candidates(directory, candidates):
    directory.mkdir(mode=0o700, exist_ok=False)
    directories = {directory}
    created = []
    try:
        for name, (_, text) in candidates.items():
            parent = directory
            for part in Path(name).parts[:-1]:
                parent = parent / part
                if parent not in directories:
                    parent.mkdir()
                    directories.add(parent)
            out = directory / name
            data = text.encode("utf-8")
            with out.open("xb") as stream:
                created.append(out)
                stream.write(data)
    except BaseException:
        for out in reversed(created):
            with suppress(FileNotFoundError):
                out.unlink()
        for parent in sorted(directories, key=lambda path: len(path.parts), reverse=True):
            # A third-party file created concurrently belongs to its owner.
            with suppress(OSError):
                parent.rmdir()
        raise


def apply_changes(root, plan, candidates):
    staged = []
    try:
        for name, (_, text) in candidates.items():
            path = rooted(root, name)
            data = text.encode("utf-8")
            fd, tmp_name = tempfile.mkstemp(prefix=".rev-", dir=path.parent)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
            except BaseException:
                with suppress(FileNotFoundError):
                    os.unlink(tmp_name)
                raise
            staged.append((name, path, Path(tmp_name)))
        # Re-verify all source and target hashes immediately before atomic swaps.
        for source in plan["sources"].values():
            frozen(rooted(root, source["path"]), source["sha256"])
        for target in plan["targets"]:
            frozen(rooted(root, target["path"]), target["base_sha256"])
        for _, path, tmp_path in staged:
            os.replace(tmp_path, path)
    except BaseException:
        for _, _, tmp_path in staged:
            with suppress(FileNotFoundError):
                tmp_path.unlink()
        raise


def diff_lines(text):
    # Unified diffs count LF-delimited lines. Other separators are manuscript text.
    *complete, tail = text.split("\n")
    lines = [line + "\n" for line in complete]
    if tail:
        lines.append(tail)
    return lines


def print_diff(name, before, after):
    for line in difflib.unified_diff(diff_lines(before), diff_lines(after),
                                     fromfile="a/" + name, tofile="b/" + name):
        sys.stdout.write(line)
        if not line.endswith("\n"):
            sys.stdout.write("\n\\ No newline at end of file\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="UTF-8 JSON plan with version, sources and targets")
    parser.add_argument("--root", type=Path, required=True, help="directory containing the frozen packet")
    parser.add_argument("--candidate-dir", type=Path, help="new directory for candidate files only")
    parser.add_argument("--apply", action="store_true",
                        help="atomically write edited files in place after re-verifying hashes")
    args = parser.parse_args(argv)
    try:
        if args.apply and args.candidate_dir is not None:
            raise ValueError("Cannot combine --apply and --candidate-dir")
        root = args.root.resolve(strict=True)
        plan = json.loads(args.plan.read_bytes())
        result = preview(root, plan)
        if args.candidate_dir is not None:
            write_candidates(args.candidate_dir, result)
        elif args.apply:
            apply_changes(root, plan, result)
    except RevisionConflict as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        print(f"Cannot build revision: {error}", file=sys.stderr)
        return 2
    for name, (before, after) in result.items():
        print_diff(name, before, after)
    return 0


if __name__ == "__main__":
    sys.exit(main())
