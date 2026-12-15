"""Serve the routine reports and post draft replies from the issue-triage and pr-review pages.

Replaces `python3 -m http.server` in the local.routine-reports LaunchAgent. GET serves the report pages
with the action token and the posted state filled in, and renders `.md` repro write-ups as HTML (`?raw=1` for
the text). POST /api/issue-triage/post and /api/pr-review/post
post a card's draft reply, or the edited text sent with it, with `gh` after checking that the page is
current and nobody commented since the draft (the page can confirm the comments and resend), and append the post to a log the routine folds back into its state.
A `close-dup` card's issue is also closed as a duplicate of the issue the card links.
POST /api/attention/done marks or unmarks an attention row as done; marks older than a day drop on each write.
Other machines get the pages read-only: no action token, and every POST is refused.

Runs on the system /usr/bin/python3 (3.9), stdlib only.
"""
import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional, Tuple
from urllib.parse import unquote, urlsplit

import repro_page

TRIAGE_POST = "/api/issue-triage/post"
PRR_POST = "/api/pr-review/post"
DONE_POST = "/api/attention/done"
DONE_TTL = timedelta(hours=24)
PRR_PAGE = "pr-review.html"
# Posted-state placeholders per page; any other page gets the issue-triage one.
PLACEHOLDERS = {PRR_PAGE: ("__PR_REVIEW_POSTED__",), "attention.html": ("__POSTED__", "__PR_REVIEW_POSTED__")}
PRR_OWNER = "music-assistant"
PRR_BOTS = {"Bot-MArley", "Copilot"}
SUPPORT = "music-assistant/support"
GH_TIMEOUT = 60
MAX_BODY = 300_000
MAX_COMMENT = 65_000
NOTE_HEADER = "> [!NOTE]"
DUPLICATE_ASK = "close-dup"  # issue-triage ask: the comment closes the issue as a duplicate
TOKEN = secrets.token_urlsafe(24)
LOOPBACK = {"127.0.0.1", "::1"}
POST_LOCK = threading.Lock()
DONE_LOCK = threading.Lock()  # separate, so a Done click never waits behind a gh post

ISSUE_QUERY = """query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $n) { id state comments(last: 20) { nodes { author { __typename login } createdAt } } }
  }
}"""
DISCUSSION_QUERY = """query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) {
    discussion(number: $n) {
      id closed
      comments(last: 20) {
        nodes { author { __typename login } createdAt replies(last: 1) { nodes { author { __typename login } createdAt } } }
      }
    }
  }
}"""
PR_QUERY = """query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $n) {
      state headRefOid
      comments(last: 20) { nodes { author { __typename login } at: createdAt body } }
      reviews(last: 20) { nodes { author { __typename login } at: submittedAt } }
      reviewThreads(last: 100) { nodes { comments(last: 5) { nodes { author { __typename login } at: createdAt } } } }
    }
  }
}"""
ADD_COMMENT = """mutation($id: ID!, $body: String!) {
  addDiscussionComment(input: {discussionId: $id, body: $body}) { comment { url } }
}"""
ISSUE_ID_QUERY = """query($owner: String!, $name: String!, $n: Int!) {
  repository(owner: $owner, name: $name) { issue(number: $n) { id } }
}"""
CLOSE_DUPLICATE = """mutation($id: ID!, $of: ID!) {
  closeIssue(input: {issueId: $id, stateReason: DUPLICATE, duplicateIssueId: $of}) { issue { id } }
}"""


class Refused(Exception):
    """A post that was turned down, with the HTTP status to answer."""

    def __init__(self, status: int, message: str, seen: Optional[str] = None) -> None:
        super().__init__(message)
        self.status = status
        self.seen = seen  # newest comment the message names; the page may confirm and resend it


def main() -> None:
    ap = argparse.ArgumentParser(description="Serve the routine reports and their Post buttons.")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--dir", default="~/.claude-teamB/routine-reports")
    ap.add_argument("--state", default="~/git/dotfiles/routines/state/issue-triage.json")
    ap.add_argument("--log", default="~/.claude-teamB/routine-state/issue-triage-actions.jsonl")
    ap.add_argument("--prr-state", default="~/git/dotfiles/routines/state/pr-review.json")
    ap.add_argument("--prr-log", default="~/.claude-teamB/routine-state/pr-review-actions.jsonl")
    ap.add_argument("--done", default="~/.claude-teamB/routine-state/attention-done.json")
    ap.add_argument("--dry-run", action="store_true", help="check everything but skip the GitHub write")
    args = ap.parse_args()
    for key in ("dir", "state", "log", "prr_state", "prr_log", "done"):
        setattr(args, key, os.path.realpath(os.path.expanduser(getattr(args, key))))
    for log in (args.log, args.prr_log, args.done):
        os.makedirs(os.path.dirname(log), exist_ok=True)
    Handler.cfg = args
    Handler.origins = {f"http://127.0.0.1:{args.port}", f"http://localhost:{args.port}"}
    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    server.daemon_threads = True
    print(f"serving {args.dir} on http://{args.bind}:{args.port}{' (dry run)' if args.dry_run else ''}", flush=True)
    server.serve_forever()


class Handler(BaseHTTPRequestHandler):
    """Static report pages plus the post endpoints."""

    cfg: argparse.Namespace
    origins: set

    def do_GET(self) -> None:
        path = self._file(urlsplit(self.path).path)
        if not path:
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        with open(path, "rb") as f:
            data = f.read()
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".md"):
            if "raw=1" in urlsplit(self.path).query.split("&"):
                ctype = "text/plain; charset=utf-8"  # browsers download text/markdown instead of showing it
            else:
                data = repro_page.render(data.decode("utf-8", "replace")).encode()
                ctype = "text/html; charset=utf-8"
        elif path.endswith(".html"):
            logs = {"__POSTED__": self.cfg.log, "__PR_REVIEW_POSTED__": self.cfg.prr_log}
            data = data.replace(b"__ACTION_TOKEN__", TOKEN.encode() if self._local() else b"")
            for placeholder in PLACEHOLDERS.get(os.path.basename(path), ("__POSTED__",)):
                posted = json.dumps(_posted(logs[placeholder])).replace("<", "\\u003c")
                data = data.replace(placeholder.encode(), posted.encode())
            if os.path.basename(path) == "attention.html":
                data = data.replace(b"__ATTENTION_DONE__", json.dumps(_done_marks(self.cfg.done)).encode())
            ctype = "text/html; charset=utf-8"
        if ctype.startswith("text/html") and not self._local():
            data = data.replace(f"http://127.0.0.1:{self.cfg.port}/".encode(), b"/")  # pages link with the loopback origin
        self._send(200, data, ctype)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        poster = {TRIAGE_POST: _post, PRR_POST: _post_pr}.get(path)
        if not poster and path != DONE_POST:
            self._json(404, {"ok": False, "error": "Unknown endpoint"})
            return
        if not self._local():
            self._json(403, {"ok": False, "error": "Read-only from this machine, act from the Mac Studio"})
            return
        own = f"http://{self.connection.getsockname()[0]}:{self.cfg.port}"
        if self.headers.get("Origin") not in self.origins | {own} or not hmac.compare_digest(
            self.headers.get("X-Action-Token", ""), TOKEN
        ):
            self._json(403, {"ok": False, "error": "Forbidden"})
            return
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            self._json(415, {"ok": False, "error": "Send application/json"})
            return
        try:
            if not poster:
                row_id, done = self._done_request()
                with DONE_LOCK:
                    _mark_done(self.cfg.done, row_id, done)
                self._json(200, {"ok": True})
                return
            req = self._request()
            with POST_LOCK:
                url = poster(self.cfg, *req)
        except Refused as e:
            self._json(e.status, {"ok": False, "error": str(e), "seen": e.seen})
            return
        self._json(200, {"ok": True, "url": url})

    def _request(self) -> Tuple[str, int, str, Optional[str], bool, Optional[str]]:
        """Parse and validate the POST body."""
        body = self._body()
        try:
            repo, n, digest, text = body["repo"], body["n"], body["hash"], body.get("body")
            close, seen = body.get("close", False), body.get("seen")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise Refused(400, "Bad request body")
        if not (isinstance(repo, str) and isinstance(n, int) and isinstance(digest, str)
                and isinstance(close, bool) and (seen is None or isinstance(seen, str))):
            raise Refused(400, "Bad request body")
        try:
            seen and _ts(seen)
        except ValueError:
            raise Refused(400, "Bad request body")
        if text is not None:
            if not isinstance(text, str) or not text.strip():
                raise Refused(400, "The reply is empty")
            if len(text) > MAX_COMMENT:
                raise Refused(400, f"The reply is over {MAX_COMMENT:,} characters")
            if not text.lstrip().startswith(NOTE_HEADER):
                raise Refused(400, "Keep the [!NOTE] header at the top")
        return repo, n, digest, text, close, seen

    def _done_request(self) -> Tuple[str, bool]:
        """Parse and validate a Done body."""
        body = self._body()
        if not isinstance(body, dict):
            raise Refused(400, "Bad request body")
        row_id, done = body.get("id"), body.get("done")
        if not (isinstance(row_id, str) and 0 < len(row_id) <= 200 and isinstance(done, bool)):
            raise Refused(400, "Bad request body")
        return row_id, done

    def _body(self) -> object:
        """Read the JSON request body."""
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_BODY:
            raise Refused(400, "Bad request body")
        try:
            return json.loads(self.rfile.read(length))
        except ValueError:
            raise Refused(400, "Bad request body")

    def _file(self, url_path: str) -> Optional[str]:
        """Map a URL path to a file in the report dir, or None."""
        parts = [p for p in unquote(url_path).split("/") if p]
        if not parts or any(p.startswith(".") for p in parts):
            return None
        path = os.path.realpath(os.path.join(self.cfg.dir, *parts))
        if not path.startswith(self.cfg.dir + os.sep) or not os.path.isfile(path):
            return None
        return path

    def _json(self, status: int, payload: dict) -> None:
        """Send a JSON answer."""
        self._send(status, json.dumps(payload).encode(), "application/json")

    def _local(self) -> bool:
        """Whether the request comes from this machine, over loopback or its own LAN address."""
        return self.client_address[0] in LOOPBACK | {self.connection.getsockname()[0]}

    def _send(self, status: int, data: bytes, ctype: str) -> None:
        """Send a complete response."""
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def _post(
    cfg: argparse.Namespace, repo: str, n: int, digest: str, text: Optional[str], close: bool, seen: Optional[str] = None
) -> str:
    """Check the card and the thread, post the edited text or else the draft, log it and return the comment URL.

    A duplicate card's issue is closed as a duplicate after the comment; `close` says the clicked button
    announced that, and a button that disagrees with the card is refused. Comments newer than the draft
    refuse the post unless `seen`, the newest comment Marvin confirmed on the page, covers them.
    """
    with open(cfg.state) as f:
        card = next(
            (c for c in json.load(f)["cards"] if (c.get("repo") or SUPPORT) == repo and c.get("n") == n), None
        )
    if not card:
        raise Refused(404, f"No card for {repo}#{n}")
    text, edited = _checked_text(cfg.log, repo, n, card.get("reply") or "", digest, text)
    discussion = bool(card.get("discussion"))
    node_id = _guard(repo, n, discussion, (card.get("gh") or {}).get("at"), seen)
    duplicate = card.get("ask") == DUPLICATE_ASK
    if close != duplicate:
        raise Refused(409, "The page is out of date, reload it")
    original_id = _original_id(card) if duplicate else ""  # a bad link refuses before anything is written
    if cfg.dry_run:
        url = f"dry-run://{repo}#{n}"
    elif discussion:
        out = _gh(["api", "graphql", "--input", "-"], json.dumps({"query": ADD_COMMENT, "variables": {"id": node_id, "body": text}}))
        url = json.loads(out)["data"]["addDiscussionComment"]["comment"]["url"]
    else:
        out = _gh(["issue", "comment", str(n), "-R", repo, "--body-file", "-"], text)
        url = next((line for line in reversed(out.split()) if line.startswith("https://")), "")
    entry = {"at": _now(), "action": "post", "repo": repo, "n": n, "discussion": discussion, "hash": digest, "url": url}
    failed = None
    if duplicate and not cfg.dry_run:
        try:
            _gh(["api", "graphql", "-f", f"query={CLOSE_DUPLICATE}", "-f", f"id={node_id}", "-f", f"of={original_id}"])
        except Refused as e:
            failed = e
        entry["closed"] = failed is None
    _log_post(cfg.log, entry, text, edited)
    if failed:
        raise Refused(502, f"The comment is posted, but closing {repo}#{n} failed. Close it on GitHub. {failed}")
    return url


def _post_pr(
    cfg: argparse.Namespace, repo: str, n: int, digest: str, text: Optional[str], close: bool, seen: Optional[str] = None
) -> str:
    """
    Check the PR card and thread, post the edited text or else the pre-read draft, log it and return the comment URL.

    Activity newer than the draft refuses the post unless `seen`, the newest one Marvin confirmed on the page, covers it.
    """
    if close:
        raise Refused(400, "A PR comment closes nothing")
    with open(cfg.prr_state) as f:
        card = next((p for p in json.load(f)["prs"] if (p.get("repo") or "server") == repo and p.get("number") == n), None)
    if not card or card.get("state", "open") != "open":
        raise Refused(404, f"No open PR card for {repo}#{n}")
    pre = card.get("preread") or {}
    text, edited = _checked_text(cfg.prr_log, repo, n, pre.get("draft_reply") or "", digest, text)
    if not text.lstrip().startswith(NOTE_HEADER):
        raise Refused(400, "Keep the [!NOTE] header at the top")
    _pr_guard(repo, n, pre.get("at"), pre.get("head") or "", seen)
    if cfg.dry_run:
        url = f"dry-run://{repo}#{n}"
    else:
        out = _gh(["pr", "comment", str(n), "-R", f"{PRR_OWNER}/{repo}", "--body-file", "-"], text)
        url = next((line for line in reversed(out.split()) if line.startswith("https://")), "")
    _log_post(cfg.prr_log, {"at": _now(), "action": "post", "repo": repo, "n": n, "hash": digest, "url": url}, text, edited)
    return url


def _checked_text(log: str, repo: str, n: int, reply: str, digest: str, text: Optional[str]) -> Tuple[str, bool]:
    """Check the draft against the page's hash and the log; return the text to post and whether it was edited."""
    if not reply.strip():
        raise Refused(409, f"{repo}#{n} has no draft reply")
    if hashlib.sha256(reply.encode("utf-8")).hexdigest()[:16] != digest:
        raise Refused(409, "The page is out of date, reload it")
    if any(e.get("repo") == repo and e.get("n") == n and e.get("hash") == digest for e in _log_entries(log)):
        raise Refused(409, "This draft was already posted")
    edited = text is not None and text.rstrip() != reply.rstrip()
    return (text if edited else reply), edited


def _log_post(log: str, entry: dict, text: str, edited: bool) -> None:
    """Append a post to the action log, with the body when it was edited."""
    entry["edited"] = edited
    if edited:
        entry["body"] = text
    with open(log, "a") as f:
        f.write(json.dumps(entry) + "\n")


def _guard(repo: str, n: int, discussion: bool, drafted_at: Optional[str], seen: Optional[str]) -> str:
    """Refuse when the thread is closed or has an unconfirmed comment newer than the draft; return the thread's node id."""
    owner, name = repo.split("/", 1)
    query = DISCUSSION_QUERY if discussion else ISSUE_QUERY
    out = _gh(["api", "graphql", "-f", f"query={query}", "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"n={n}"])
    node = json.loads(out)["data"]["repository"]["discussion" if discussion else "issue"]
    if not node:
        raise Refused(404, f"{repo}#{n} was not found on GitHub")
    if node.get("closed") or node.get("state") == "CLOSED":
        raise Refused(409, f"{repo}#{n} is closed")
    comments = node["comments"]["nodes"]
    # Discussion replies sit inside threads, so the newest one can hide under an older top-level comment.
    comments += [r for c in comments for r in (c.get("replies") or {}).get("nodes", [])]
    # The routine leaves bot comments out of gh.at, so the triage bot's auto-reply must not block a post.
    people = [c for c in comments if (c.get("author") or {}).get("__typename") != "Bot"]
    _confirm_newer(people, "createdAt", _ts(drafted_at) if drafted_at else None, seen, "comments")
    return node.get("id", "")


def _original_id(card: dict) -> str:
    """Node id of the issue a duplicate card links as its original."""
    link = next((x for x in card.get("links") or [] if x.get("rel") == "duplicate_of"), None)
    if not link:
        raise Refused(409, "The card names no issue it duplicates")
    repo, n = link["id"].rsplit("#", 1)
    owner, name = repo.split("/", 1)
    out = _gh(["api", "graphql", "-f", f"query={ISSUE_ID_QUERY}", "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"n={n}"])
    issue = json.loads(out)["data"]["repository"]["issue"]
    if not issue:
        raise Refused(404, f"{link['id']} was not found on GitHub")
    return issue["id"]


def _pr_guard(repo: str, n: int, drafted_at: Optional[str], head: str, seen: Optional[str]) -> None:
    """Refuse when the PR is closed or merged, has a new head, or a person commented or reviewed after the draft unconfirmed."""
    query = ["api", "graphql", "-f", f"query={PR_QUERY}", "-f", f"owner={PRR_OWNER}", "-f", f"name={repo}", "-F", f"n={n}"]
    pr = json.loads(_gh(query))["data"]["repository"]["pullRequest"]
    if not pr:
        raise Refused(404, f"{repo}#{n} was not found on GitHub")
    if pr["state"] != "OPEN":
        raise Refused(409, f"{repo}#{n} is {pr['state'].lower()}")
    if not head or not pr["headRefOid"].startswith(head):
        raise Refused(409, f"{repo}#{n} has new commits since the draft. Check the PR first.")
    try:
        drafted = _ts(drafted_at) if drafted_at else None
    except ValueError:
        raise Refused(409, "The pre-read has no valid timestamp, wait for the next run")
    events = pr["comments"]["nodes"] + pr["reviews"]["nodes"]
    events += [c for t in pr["reviewThreads"]["nodes"] for c in t["comments"]["nodes"]]
    # Pending reviews have no submittedAt. Marvin's own comments count: they may already answer the ask.
    people = [e for e in events if e.get("at") and not _is_bot(e.get("author") or {}) and not _bot_ping(e)]
    _confirm_newer(people, "at", drafted, seen, "activity")


def _confirm_newer(events: list, at: str, drafted: Optional[datetime], seen: Optional[str], what: str) -> None:
    """Refuse naming everyone who posted after the draft, unless Marvin already confirmed the newest of them."""
    newer = sorted((e for e in events if not drafted or _ts(e[at]) > drafted), key=lambda e: _ts(e[at]))
    if not newer or (seen and _ts(newer[-1][at]) <= _ts(seen)):
        return
    who = ", ".join(dict.fromkeys((e.get("author") or {}).get("login") or "ghost" for e in newer))
    raise Refused(409, f"New {what} from {who} since the draft, last at {newer[-1][at]}.", seen=newer[-1][at])


def _bot_ping(event: dict) -> bool:
    """Whether a comment is only an @Bot-MArley recheck, review or merge request, which the routine posts as Marvin."""
    return bool(re.fullmatch(r"\s*@Bot-MArley\s+(recheck|review|merge)\s*", event.get("body") or ""))


def _is_bot(author: dict) -> bool:
    """Whether a GitHub author is a bot or one of the review bots."""
    login = author.get("login") or ""
    return author.get("__typename") == "Bot" or login in PRR_BOTS or login.endswith("[bot]")


def _gh(args: list, stdin: Optional[str] = None) -> str:
    """Run gh and return stdout; a failure becomes a 502 with gh's stderr."""
    gh = shutil.which("gh") or "/opt/homebrew/bin/gh"
    try:
        res = subprocess.run([gh, *args], input=stdin, capture_output=True, text=True, timeout=GH_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Refused(502, f"gh failed: {e}")
    if res.returncode:
        raise Refused(502, f"gh failed: {(res.stderr or res.stdout).strip()[-500:]}")
    return res.stdout


def _posted(log: str) -> dict:
    """Latest post per repo#n, as the page's POSTED map."""
    return {
        f"{e['repo']}#{e['n']}": {"hash": e.get("hash"), "url": e.get("url"), "body": e.get("body"), "closed": e.get("closed")}
        for e in _log_entries(log)
    }


def _log_entries(log: str) -> list:
    """Post entries from the action log, skipping lines that don't parse."""
    entries = []
    try:
        with open(log) as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("action") == "post" and "repo" in e and "n" in e:
                    entries.append(e)
    except FileNotFoundError:
        pass
    return entries


def _mark_done(path: str, row_id: str, done: bool) -> None:
    """Set or clear a row's done mark, dropping marks older than DONE_TTL, and swap the file in atomically."""
    cutoff = datetime.now(timezone.utc) - DONE_TTL
    marks = {k: v for k, v in _done_marks(path).items() if _ts(v) > cutoff}
    if done:
        marks[row_id] = _now()
    else:
        marks.pop(row_id, None)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".attention-done.")
    with os.fdopen(fd, "w") as f:
        json.dump(marks, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def _done_marks(path: str) -> dict:
    """Done marks by row id, or {} before the first one."""
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def _ts(value: str) -> datetime:
    """Parse a GitHub ISO timestamp."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _now() -> str:
    """Current UTC time in ISO-8601."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    main()
