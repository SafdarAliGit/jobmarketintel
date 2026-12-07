from __future__ import annotations

from pathlib import Path

import yaml

SEED_DIR = Path(__file__).resolve().parent / "seeds"


def parse_alias(token: str) -> dict:
    token = token.strip()
    cs = amb = False
    if token.startswith("!"):
        cs, token = True, token[1:]
    elif token.startswith("?"):
        cs, amb, token = True, True, token[1:]
    elif token.startswith("~"):
        amb, token = True, token[1:]
    return {"alias": token.strip(), "case_sensitive": cs, "ambiguous": amb}


def load_taxonomy(path: Path | None = None) -> list[dict]:
    path = path or SEED_DIR / "skill_taxonomy.txt"
    out, seen = [], set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 4:
            raise ValueError(f"{path.name}:{lineno}: expected 4 fields")
        name, kind, cat, aliases_raw = parts
        aliases = [parse_alias(a) for a in aliases_raw.split(";") if a.strip()]
        keys = {a["alias"].casefold() for a in aliases}
        if name.casefold() not in keys:
            aliases.insert(0, {"alias": name, "case_sensitive": False, "ambiguous": False})
        uniq = []
        for a in aliases:
            k = a["alias"].casefold()
            if k in seen:
                raise ValueError(f"{path.name}:{lineno}: alias {a['alias']!r} already used")
            seen.add(k)
            uniq.append(a)
        out.append({"name": name, "kind": kind, "category": None if cat == "-" else cat, "aliases": uniq})
    return out


def load_categories() -> list[dict]:
    return yaml.safe_load((SEED_DIR / "categories.yaml").read_text(encoding="utf-8"))


def load_qualifications() -> dict:
    return yaml.safe_load((SEED_DIR / "qualifications.yaml").read_text(encoding="utf-8"))
