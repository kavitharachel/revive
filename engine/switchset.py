"""
Legacy switches, language-independent.

A switch re-creates ONE behaviour of the legacy source program inside an in-memory shadow of
the target port, as exact-once text patches on the port's source. Credited as a cause only on a
byte-exact match with the real legacy output (engine/replay.py).
"""
from __future__ import annotations

import hashlib


class SwitchSet:
    def __init__(self, switches: dict[str, dict]):
        self.switches = switches
        self.order = list(switches)

    def canonical(self, switch_ids) -> tuple[str, ...]:
        ids = set(switch_ids)
        unknown = ids - set(self.switches)
        if unknown:
            raise ValueError(f'unknown legacy switch(es): {sorted(unknown)}')
        return tuple(s for s in self.order if s in ids)

    def key(self, switch_ids) -> str:
        return '+'.join(self.canonical(switch_ids)) or 'PORT'

    def build_shadow(self, source: str, switch_ids) -> tuple[str | None, str | None]:
        """Return (shadow_source, None) or (None, reason). Pure text transform."""
        out = source
        for sid in self.canonical(switch_ids):
            for old, new in self.switches[sid]['patches']:
                n = out.count(old)
                if n != 1:
                    return None, f'{sid}: patch target found {n} times: {old.strip()[:60]!r}'
                out = out.replace(old, new)
        return out, None

    def switch_for_rule(self) -> dict[str, str]:
        return {r: s for s, d in self.switches.items() for r in d['rules']}

    def rules_of(self, switch_ids, detected_rules=None) -> list[str]:
        """Rules of the causal switches; narrowed to the rules seen in the input when they overlap."""
        rules = {r for s in switch_ids for r in self.switches[s]['rules']}
        seen = rules & set(detected_rules or [])
        return sorted(seen or rules)


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()
