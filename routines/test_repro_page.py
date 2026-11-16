from repro_page import render

SAMPLE = """# music-assistant/support#6964: Greyed out <script>alert(1)</script> tracks
outcome: hw
minutes: 12
steps:
1. Run `lab run --ref dev`.
2. Add a second provider.
evidence:
```
DEBUG <b>raw</b> line
```
"""


def test_heading_and_issue_link() -> None:
    page = render(SAMPLE)
    assert "<title>music-assistant/support#6964: Greyed out &lt;script&gt;" in page
    assert "<h1>music-assistant/support#6964: Greyed out &lt;script&gt;" in page
    assert 'href="https://github.com/music-assistant/support/issues/6964"' in page


def test_key_lines() -> None:
    page = render(SAMPLE)
    assert '<span class="label">minutes</span>12' in page
    assert '<span class="badge ok">reproduced</span>' in page
    assert '<h2 class="label">steps</h2>' in page


def test_ordered_list_with_inline_code() -> None:
    page = render(SAMPLE)
    assert "<ol><li>Run <code>lab run --ref dev</code>.</li><li>Add a second provider.</li></ol>" in page


def test_code_fence() -> None:
    assert "<pre><code>DEBUG &lt;b&gt;raw&lt;/b&gt; line</code></pre>" in render(SAMPLE)


def test_escapes_script() -> None:
    assert "<script>" not in render(SAMPLE)
