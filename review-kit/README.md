# Review kit

Turns a branch's diff plus a short narrative JSON into one self-contained HTML review page: summary, before and after table, Decide cards, the PR draft, and the diff in reading order with notes. The page makes no network requests and works from disk or from the report server. The `review-brief` skill tells an agent how to write the narrative and when to build the page.

Ported from [maximmaxim345/dotfiles](https://github.com/maximmaxim345/dotfiles) (`claude/review-kit/` and `claude/skills/review-brief/`), MIT licensed, see `LICENSE.md`. `build_review.py`, `assets/` and `tests/test_review_kit.py` are upstream code (the test only has its kit path adjusted). `KIT.md` is the upstream README and the full reference for the narrative format. Its board, desk and Open PR parts don't apply here: those page features stay dormant.

## Commands

```sh
KIT=/Users/marvin/git/dotfiles/review-kit/build_review.py

# List hunks to write the narrative against
python3 $KIT review --repo . --base origin/dev --list-hunks --json

# Build the page (uv brings Pygments for syntax colors)
uv run $KIT review --repo . --base origin/dev --narrative review-<sha>.json -o review-<sha>.html

# Round two: only what changed since the head Marvin reviewed
uv run $KIT review --repo . --base origin/dev --since <reviewed head> --narrative review-<sha>.json -o review-<sha>.html

# Kit tests
cd review-kit/tests && python3 -m unittest test_review_kit
```

## Where pages go

- Built in `<git common dir>/review-pages/<branch, / as ->/review-<short head>.html`, next to its narrative JSON and the `reviewed-head` file.
- Copied to `~/.claude-teamB/routine-reports/reviews/<repo>-<branch>-<short head>.html`, which `routines/report_server.py` serves at `http://127.0.0.1:8765/reviews/<file>` for the T3 side panel.
- The answer comes back as the page's Copy for chat text, pasted into the thread that built it.

`review-paths.json` lists per repo the paths that always get a "Look closely" tag (models, stored settings, migrations, strings, rule text).
