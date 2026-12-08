#!/usr/bin/env python3
"""Keep the GitHub Pages copy of this repo under the 1 GB limit.

Writes _config.yml with an `exclude:` list. Nothing is deleted: excluded files stay
on this Mac and on GitHub, they just stop being served from pajando.github.io.

Served: files linked from the websites or waiting in the post queue, anything under
brand/, and post folders added in the last --days days.

Usage: python3 tools/site_trim.py [--days 1] [--write]
"""
import argparse, glob, os, re, subprocess, time

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "ojedaworks-media")
QUEUE = os.path.join(HOME, "Library/Application Support/ojedaworks/queue")
LINK = re.compile(r"pajando\.github\.io/ojedaworks-media/([A-Za-z0-9_./%-]+)")
ALWAYS = ["posts/website-speed-restaurant-reel.mp4"]  # used by ~/ig_noon_post.sh


def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True, check=True).stdout


def linked():
    paths = glob.glob(os.path.join(QUEUE, "*.json"))
    for site in ("ojeda-works", "ai-visibility-audit", "myownhit"):
        for ext in ("html", "js", "json", "xml"):
            paths += glob.glob(os.path.join(HOME, site, "**", "*." + ext), recursive=True)
    found = set(ALWAYS)
    for p in paths:
        with open(p, errors="ignore") as f:
            found.update(LINK.findall(f.read()))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=1)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    sizes = {}
    for line in git("ls-tree", "-r", "-l", "-z", "HEAD").split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            sizes[path] = int(meta.split()[3])

    keep = linked()
    missing = sorted(k for k in keep if k not in sizes)
    since = int(time.time() - a.days * 86400)
    recent = {p for p in git("log", f"--since={since}", "--diff-filter=A", "--name-only",
                             "--format=").splitlines() if p.startswith("posts/")}

    served = {p for p in sizes
              if p in keep or p in recent or p.startswith("brand/") or p == "README.md"}

    # Shortest exclude list: a whole folder when nothing in it is served.
    live_dirs = set()
    for p in served:
        parts = p.split("/")
        live_dirs.update("/".join(parts[:i]) for i in range(1, len(parts)))
    exclude = set()
    for p in sizes:
        if p in served or p == "_config.yml":
            continue
        parts = p.split("/")
        for i in range(1, len(parts) + 1):
            head = "/".join(parts[:i])
            if head not in live_dirs:
                exclude.add(head)
                break

    total = sum(sizes[p] for p in served)
    print(f"served {len(served)} files, {total / 1e6:.0f} MB of {sum(sizes.values()) / 1e6:.0f} MB")
    if missing:
        print(f"linked but not in the repo ({len(missing)}):", *missing[:10], sep="\n  ")
    if total > 900e6:
        raise SystemExit("Still too close to 1 GB; not writing.")
    if a.write:
        with open(os.path.join(REPO, "_config.yml"), "w") as f:
            f.write("# Written by tools/site_trim.py. Excluded files are still in the repo.\nexclude:\n")
            f.writelines(f'  - "{e}"\n' for e in sorted(exclude))
        print(f"wrote _config.yml with {len(exclude)} exclusions")


if __name__ == "__main__":
    main()
