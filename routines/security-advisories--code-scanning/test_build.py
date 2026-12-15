import importlib.util
from pathlib import Path

# Several routines have a build.py, so this one loads under another module name.
_spec = importlib.util.spec_from_file_location("security_build", Path(__file__).with_name("build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

DRAFT = {"title": "Reply to reporter", "text": "Thanks <b>&</b> see below"}


def _adv(column: str, **over: object) -> dict:
    return {"id": "GHSA-abcd-efgh-ijkl", "label": "GHSA-abcd-efgh-ijkl", "url": "https://example.invalid/adv",
            "column": column, "title": "Advisory", "severity": "high", "badges": [], "status": []} | over


def _alert(**over: object) -> dict:
    return {"id": "cs-190", "label": "#190 py/rule", "url": "https://example.invalid/cs", "column": "new",
            "title": "Alert", "severity": "medium", "status": [], "pr": None, "fix_thread": None} | over


def test_quick_actions() -> None:
    triage = _adv("draft", draft_comment=DRAFT, fix_thread=None, pr=None)
    accepted = _adv("open", draft_comment=None, pr={"label": "server#1", "url": "u"},
                    remaining_steps=[{"step": "cve"}, {"step": "publish"}])
    requested = _adv("open", pr={"label": "server#1", "url": "u"}, remaining_steps=[{"step": "publish"}])
    closed_dup = _adv("fp", duplicate_of="GHSA-wxyz-0000-0000", remaining_steps=[])
    open_dup = _adv("fp", duplicate_of="GHSA-wxyz-0000-0000", remaining_steps=[{"step": "close_duplicate"}])
    always = [("Discuss", "discuss abcd"), ("Sync", "sync abcd")]
    assert build._quick_actions(triage) == [("Fix", "fix abcd"), *always]
    assert build._quick_actions(accepted) == [("CVE requested", "cve requested abcd"), *always]
    assert build._quick_actions(requested) == always
    assert build._quick_actions(_adv("fp")) == [("Close", "close abcd"), *always]
    assert build._quick_actions(open_dup) == [("Close", "close abcd"), *always]
    assert build._quick_actions(closed_dup) == always
    assert build._quick_actions(_alert()) == [
        ("Dismiss", "dismiss cs-190"), ("Fix", "fix cs-190"), ("Discuss", "discuss cs-190"), ("Sync", "sync cs-190")]


def test_render_full_renders_cards_as_dialogs() -> None:
    adv = _adv("draft", draft_comment=DRAFT)
    html = build.render_full({"advisories": [adv], "code_scanning": [_alert(draft_comment=None)]})
    assert '<dialog class="card" id="card-GHSA-abcd-efgh-ijkl"' in html
    assert '<dialog class="card" id="card-cs-190"' in html
    assert '<details class="card"' not in html
    assert '">\nThanks &lt;b&gt;&amp;&lt;/b&gt; see below</textarea>' in html
    assert 'data-cmd="dismiss cs-190"' in html
