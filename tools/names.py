"""docs/names.tsv (Japanese<TAB>English: names and short interface texts) into script/, by Japanese.

    python -X utf8 tools/names.py [--dry]     every entry outside dialogue whose whole Japanese is in the list"""
import sys

import batches

NOT_NAMES = {"dialogue", "battle message", "choice", "description", "extras text"}


def main(dry):
    names = dict(line.split("\t") for line in (batches.ROOT / "docs/names.tsv").read_text(encoding="utf-8").splitlines())
    entries, new, bad, used = batches.index(), {}, [], set()
    for i, u in entries.items():
        jp = f"{u['jp']}@{u['box'].group}"                  # a row for one kind of box goes before the general one
        jp = jp if jp in names else u["jp"]
        if u["box"].group in NOT_NAMES or jp not in names:
            continue
        used.add(jp)
        new[i] = names[jp]
        bad += [f"{i} {u['jp']}: {p}" for p in batches.problems(u, new[i], [])]
    bad += [f"{jp}: in no box" for jp in names if jp not in used]
    print("\n".join(bad) or "OK", f"\n{len(new)} lines")
    if not bad and not dry:
        batches.merge(new, True)
    return bool(bad)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main("--dry" in sys.argv))
