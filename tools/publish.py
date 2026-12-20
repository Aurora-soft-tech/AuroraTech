"""Publish a preview of the site to GitHub Pages (https://<user>.github.io/).

    python tools/publish.py                    # to OWNER below (or the logged-in account)
    python tools/publish.py --owner someorg     # to https://someorg.github.io/

Uses whichever account the GitHub CLI is logged in with (`gh auth status`; switch accounts with
`gh auth switch`). The first run creates the public repo <user>/<user>.github.io and turns on
Pages; later runs just push the new build.

Only the built output (dist/) is pushed, so the source (src/, tools/, design/, blender/ …) never
leaves this machine. The preview copy is marked noindex and its robots.txt blocks crawlers, so it
can't compete in search with the real domain later. There is no server on Pages, so the contact
form falls back to the visitor's mail app.

Needs: git and the GitHub CLI (gh), logged in.
"""
import datetime
import pathlib
import shutil
import subprocess
import sys

if sys.version_info < (3, 10):
    # Path.write_text(newline=...) arrived in Python 3.10; some build images still ship 3.9.
    def _write_text(self, data, encoding=None, errors=None, newline=None):
        with self.open("w", encoding=encoding, errors=errors, newline=newline) as f:
            return f.write(data)
    pathlib.Path.write_text = _write_text

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
WORK = ROOT / ".publish"                     # a local clone of the Pages repo (gitignored)
BRANCH = "main"
# where the preview lives: a GitHub organization (or user) the logged-in account can create repos in.
# Empty = the logged-in account itself.
OWNER = "auroratechme"
NOINDEX = '<meta name="robots" content="noindex, nofollow">'


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, capture_output=True)


def gh(*args, check=True):
    return run(["gh", *args], check=check)


def git(*args, check=True):
    return run(["git", *args], cwd=WORK, check=check)


def main():
    user = gh("api", "user", "--jq", ".login").stdout.strip()
    token = gh("auth", "token").stdout.strip()
    owner = sys.argv[sys.argv.index("--owner") + 1] if "--owner" in sys.argv else (OWNER or user)
    if owner != user and gh("api", f"orgs/{owner}", check=False).returncode != 0:
        print(f"(the organization {owner} doesn't exist yet: publishing to {user} instead)")
        owner = user
    site = f"{owner.lower()}.github.io"          # Pages site repos are named in lowercase
    name = f"{owner}/{site}"
    url = f"https://github.com/{name}.git"
    # push with this account's token, not whatever git has stored for github.com
    push_url = f"https://{user}:{token}@github.com/{name}.git"
    print(f"Publishing to https://{site}/ (as GitHub account {user})")

    if gh("repo", "view", name, check=False).returncode != 0:
        gh("repo", "create", name, "--public",
           "--description", "Aurora Tech website, live preview (built site only)",
           "--homepage", f"https://{site}")

    subprocess.run([sys.executable, str(ROOT / "tools/build.py")], check=True)

    # a local clone made for another account is useless here: start over
    if (WORK / ".git").exists() and git("remote", "get-url", "origin", check=False).stdout.strip() != url:
        shutil.rmtree(WORK)
    if not (WORK / ".git").exists():
        if WORK.exists():
            shutil.rmtree(WORK)
        WORK.mkdir()
        git("init", "-q")
        git("remote", "add", "origin", url)
        if git("ls-remote", "--heads", push_url, BRANCH, check=False).stdout.strip():
            git("fetch", "-q", push_url, BRANCH)
            git("checkout", "-q", "-B", BRANCH, "FETCH_HEAD")
        else:
            git("checkout", "-q", "-B", BRANCH)

    # replace the published copy with the fresh build
    for item in WORK.iterdir():
        if item.name == ".git":
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    shutil.copytree(DIST, WORK, dirs_exist_ok=True)

    # preview only: keep it out of search engines
    for page in WORK.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        if NOINDEX not in html:
            page.write_text(html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + NOINDEX, 1),
                            encoding="utf-8", newline="\n")
    (WORK / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8", newline="\n")
    (WORK / ".nojekyll").write_text("", encoding="utf-8")   # serve files as they are, no Jekyll pass

    git("add", "-A")
    if not git("status", "--porcelain").stdout.strip():
        print("Nothing changed since the last publish.")
        return
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    message = f"Publish preview {stamp}\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    git("-c", f"user.name={user}", "-c", f"user.email={user}@users.noreply.github.com", "commit", "-q", "-m", message)
    git("push", "-q", push_url, f"HEAD:{BRANCH}")

    # turn on Pages, serving the main branch as it is (already on: GitHub answers 409, which is fine)
    gh("api", "-X", "POST", f"repos/{name}/pages", "-f", "build_type=legacy",
       "-f", f"source[branch]={BRANCH}", "-f", "source[path]=/", check=False)
    print(f"Published. Live at https://{site}/ within a minute or two.")


if __name__ == "__main__":
    main()
