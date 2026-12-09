#!/usr/bin/env python3
"""Check that the installed agent skills match apm.lock.yaml.

Fails when a skill was edited in place, and when the lock names a version
that isn't installed, as on a pull request of Dependabot's before the
Skills workflow has run. Needs no network and no APM: it compares hashes
the way APM computes them (apm_cli/utils/content_hash.py in APM 0.34.0).
"""
import hashlib
import pathlib
import sys

LOCK = pathlib.Path("apm.lock.yaml")


def dependencies(text):
    """Yield (name, content hash, deployed paths) for each locked package."""
    section = key = dep = None
    for line in text.splitlines():
        if line and not line.startswith((" ", "-")):
            section = line.rstrip(":")
            continue
        if section != "dependencies":
            continue
        if line.startswith("- "):
            if dep:
                yield dep
            dep, line = {"name": "?", "hash": None, "paths": []}, "  " + line[2:]
        if dep is None:
            continue
        if line.startswith("  - ") and key == "deployed_files":
            dep["paths"].append(line[4:].strip())
        elif line.startswith("  ") and not line.startswith("   "):
            key, _, value = line.strip().partition(":")
            value = value.strip()
            if key == "name":
                dep["name"] = value
            elif key == "content_hash":
                dep["hash"] = value
    if dep:
        yield dep


def package_hash(root):
    """APM's hash of a package: each file's path, then its bytes, sorted."""
    files = sorted(
        (p.relative_to(root).as_posix(), p)
        for p in root.rglob("*")
        if p.is_file() and not p.is_symlink()
    )
    digest = hashlib.sha256()
    for name, path in files:
        digest.update(name.encode())
        digest.update(path.read_bytes())
    return "sha256:" + digest.hexdigest()


def main():
    failed = False
    for dep in dependencies(LOCK.read_text()):
        # The package's directory is the shortest path the lock lists.
        roots = sorted((pathlib.Path(p) for p in dep["paths"]), key=lambda p: len(p.parts))
        if not roots or not dep["hash"]:
            print(f"{dep['name']}: {LOCK} records no installed files or no hash.")
            failed = True
        elif not roots[0].is_dir():
            print(f"{dep['name']}: {roots[0]} is missing.")
            failed = True
        elif package_hash(roots[0]) != dep["hash"]:
            print(f"{dep['name']}: {roots[0]} differs from {LOCK}.")
            failed = True
    if failed:
        print(
            "\nIf a skill was edited here, revert it and change the skill in its\n"
            "source repository. If apm.yml names a new version, install it:\n"
            "  uvx --from apm-cli==0.34.0 apm install"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
