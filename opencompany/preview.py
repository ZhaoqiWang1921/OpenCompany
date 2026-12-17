"""Embed sixteen offline project outcomes in the standalone walkthrough."""
import argparse
import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from .runtime import Company

PAGE = Path(__file__).parent.parent / "docs" / "index.html"
BEGIN = "/* sample:start */"
END = "/* sample:end */"


def scenario(db, backfill, photo, hire, paid):
    def never_paid(key):
        raise RuntimeError("The demo cannot use a model provider")

    company = Company(db, never_paid, background=False)
    company.sample()
    for kind, choice in (("team", True), ("direction", backfill), ("design", photo),
                         ("hire", hire), ("external_spend", paid), ("acceptance", True)):
        while company.tick():
            pass
        item, = (i for i in company.state["inbox"] if i["status"] == "pending")
        if item["kind"] != kind:
            raise RuntimeError(f"Expected {kind}, got {item['kind']}")
        company.decide(item["id"], choice)
    s = company.snapshot()
    run = s["run"]
    if run["status"] != "completed" or run["spent"] or run["held"]:
        raise RuntimeError("Expected an accepted, zero-cost sample")
    assert [e["kind"] for e in s["events"] if e["kind"] in ("rework","question","reply","apply")] == [
        "rework", "question", "reply", "apply"]
    doc, = (a for a in s["artifacts"] if a["task"] == run["accepted"])
    return dict(text=doc["text"], team=len(s["agents"]),
                reviews=sum(t.get("verdict") == "pass" for t in s["tasks"]))


def build(html):
    with TemporaryDirectory() as folder:
        cases = {"".join(map(str, path)): scenario(Path(folder)/"sample.db", *map(bool, path))
                 for path in product((0, 1), repeat=4)}
    # Also ship the office offline. No CDN, build tools or separate JS file needed.
    web = Path(__file__).parent / "web"
    theme = (web / "theme.css").read_text(encoding="utf8")
    head, rest = html.split("/* theme:start */")
    _, tail = rest.split("/* theme:end */")
    html = head + "/* theme:start */\n" + theme + "/* theme:end */" + tail
    office = (web / "office.js").read_text(encoding="utf8")
    head, rest = html.split("/* office:start */")
    _, tail = rest.split("/* office:end */")
    html = head + "/* office:start */\n" + office + "/* office:end */" + tail
    before, rest = html.split(BEGIN)
    _, after = rest.split(END)
    data = json.dumps(cases, ensure_ascii=False, indent=2, sort_keys=True).replace("<", r"\u003c")
    return before + BEGIN + "\n" + data + "\n" + END + after


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    original = PAGE.read_text(encoding="utf8")
    updated = build(original)
    if parser.parse_args().check:
        if updated != original:
            raise SystemExit("Stale demo. Run python3 -B -m opencompany.preview")
    else:
        PAGE.write_text(updated, encoding="utf8")
    print("Verified 16 offline decision paths")
