"""The gate of phase 6 (tools/batches.py): a changed line re-opens its chapter; honorifics stay."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches  # noqa: E402
import boxes_px  # noqa: E402


def test_changed_line_reopens_its_chapter(tmp_path, monkeypatch):
    lines = [{"id": "a:000000", "speaker": "", "jp": "あ", "en": "One"}, {"id": "b:000000", "speaker": "", "jp": "い", "en": "Two"}]
    monkeypatch.setattr(batches, "story", lambda synopsis: [("Episode 1", lines[:1]), ("Episode 2", lines[1:2])])
    monkeypatch.setattr(batches, "index", lambda: {u["id"]: u for u in lines})
    batches.chapters(None, tmp_path)
    manifest = tmp_path / "manifest.tsv"
    rows = [f"{p.stem}\t{p}\t{batches.hashlib.sha1(p.read_bytes()).hexdigest()}\t0" for p in sorted(tmp_path.glob("*.txt"))]
    manifest.write_text("\n".join(rows), encoding="utf-8")
    assert batches.unreviewed(manifest, None) == []
    lines[1]["en"] = "Three"
    assert batches.unreviewed(manifest, None) == ["02_episode_2"]
    lines[1]["en"] = "Two"
    lines.append({"id": "c:000000", "speaker": "", "jp": "う", "en": "Four"})
    assert batches.unreviewed(manifest, None) == ["lines in no chapter"]
    lines.pop()
    manifest.write_text(rows[0], encoding="utf-8")
    assert batches.unreviewed(manifest, None) == ["02_episode_2"]


def test_changed_last_copy_fails(monkeypatch):
    monkeypatch.setattr(batches, "width_problems", lambda u, en: [])
    places = [("scenario/a", {"id": str(n), "jp": "あ", "en": "Let's go."}) for n in range(3)]
    entries = {"a:0": {"id": "a:0", "jp": "あ", "en": "Let's go.", "places": places}}
    assert batches.lint(entries, []) == 0
    places[-1][1]["en"] = "Let's move."
    assert batches.lint(entries, []) == 1


def test_dono_stays():
    terms = [(["九条"], ["Kujou"], []), (["学院長"], ["Headmaster"], [])]

    def wrong(jp, en):
        u = {"jp": jp, "box": boxes_px.DIALOGUE, "places": []}
        return [p for p in batches.problems(u, en, terms) if "honorific" in p]
    assert wrong("九条どのに", "To Kujou.") and wrong("学院長どのの力量", "Your ability, Headmaster.")
    assert not wrong("九条どのに", "To Kujou-dono.") and not wrong("九条、どの部屋？", "Kujou, which room?")
