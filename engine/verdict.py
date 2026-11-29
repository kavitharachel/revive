"""
Forensic verdict, language-independent (moved from fuzz/casefile.py; rules unchanged).

  FAITHFUL             port output == legacy output, byte for byte
  APPROVED_DIVERGENCE  differs only by a declared correction, PROVEN by counterfactual replay
                       where an oracle exists
  PORT_DEFECT          differs and no declared behaviour reproduces the legacy output
  UNRESOLVED           not proven either way: held for human review, never counted as a pass

Rule sets come from the pair's declared-fixes ledger:
  approved      rules whose decision is a correction (DO_NOT_COPY, REFUSE_INPUT, NO_ORACLE)
  refuse        REFUSE_INPUT rules: approved only if the port refused the record
  no_oracle     NO_ORACLE rules: the legacy program stops without a complete output
"""
from __future__ import annotations

REJECT_PREFIX = 'RecordFormatError:'


def rule_sets(ledger) -> dict:
    by = ledger['by_rule']
    return {'approved': frozenset(r for r, e in by.items() if e['decision'] != 'PRESERVE_LEGACY'),
            'refuse': frozenset(r for r, e in by.items() if e['decision'] == 'REFUSE_INPUT'),
            'no_oracle': frozenset(r for r, e in by.items() if e['decision'] == 'NO_ORACLE')}


def forensic_verdict(cmp_verdict: str, port_error, proof: dict, detected, *, approved, refuse, no_oracle,
                     legacy: str = 'COBOL') -> tuple[str, str]:
    """Return (verdict, reason). Pure function."""
    p = proof.get('proof')
    stop = '/'.join(sorted(no_oracle)) or 'no oracle'
    if proof.get('worker_error'):
        return 'UNRESOLVED', 'The isolated port runner failed; nothing can be concluded. ' + proof['worker_error']
    if cmp_verdict == 'MATCH' or p == 'NONE_NEEDED':
        return 'FAITHFUL', f'The port output equals the {legacy} output byte for byte.'
    if port_error and not port_error.startswith(REJECT_PREFIX):
        return 'PORT_DEFECT', f'The port crashed: {port_error}'
    if p == 'SHADOW_INVALID':
        return 'UNRESOLVED', ('A legacy switch could not be applied to this port (its source differs at the patch '
                              'point), so it cannot be shown that no approved behaviour explains the difference.')
    stopped = any(r in detected for r in no_oracle)
    if p == 'PARTIAL_NOT_REPRODUCED':
        if stopped:
            return 'PORT_DEFECT', (f'{legacy} stopped before finishing ({stop}), but the lines it did write differ from '
                                   'the port and no approved behaviour reproduces them.')
        return 'UNRESOLVED', f'{legacy} produced no complete report and no approved rule explains why. Needs review.'
    if p in ('NO_ORACLE', 'PARTIAL_PROVEN'):
        if not stopped:
            return 'UNRESOLVED', f'{legacy} produced no complete report and no approved rule explains why. Needs review.'
        head = f'{legacy} stopped before finishing ({stop}, no full oracle). Approved: keep the port.'
        if legacy == 'COBOL':
            head = 'COBOL stopped before finishing (D3, no full oracle). Approved: keep Python.'
        if p == 'PARTIAL_PROVEN':
            rules = proof.get('causal_rules') or []
            if not all(r in approved for r in rules):
                return 'PORT_DEFECT', f'The lines {legacy} wrote are reproduced only by a behaviour that is not approved.'
            return 'APPROVED_DIVERGENCE', (head + f' Every line {legacy} wrote before stopping is reproduced byte for '
                                           'byte by re-creating only ' + ', '.join(rules) + ' inside the port.')
        pre = proof.get('partial_prefix_agrees')
        extra = f' The port output starts with every line {legacy} wrote before stopping.' if pre else ''
        return 'APPROVED_DIVERGENCE', head + extra
    if p == 'PROVEN':
        rules = proof.get('causal_rules') or []
        ref = [r for r in rules if r in refuse]
        if ref and not (port_error or '').startswith(REJECT_PREFIX):
            return 'PORT_DEFECT', ('The difference comes from ' + ', '.join(ref) + ', but the declared-fixes '
                                   'ledger requires the port to refuse that input (RecordFormatError). This port '
                                   'processed it instead.')
        if rules and all(r in approved for r in rules):
            return 'APPROVED_DIVERGENCE', ('Proven by counterfactual replay: re-creating only '
                                           + ', '.join(rules) + f' inside the port reproduces the {legacy} report '
                                           'byte for byte.')
        return 'PORT_DEFECT', 'Reproduced only by a behaviour that is not approved.'
    if p == 'REFUSAL_ONLY' and any(r in refuse for r in detected):
        if legacy == 'COBOL':
            return 'APPROVED_DIVERGENCE', ('The port refused input outside the unsigned PIC 9 contract (D7/D8). '
                                           'Not verified that the refusal is the only difference.')
        return 'APPROVED_DIVERGENCE', ('The port refused input that the declared-fixes ledger says must be refused ('
                                       + ', '.join(sorted(r for r in refuse if r in detected))
                                       + '). Not verified that the refusal is the only difference.')
    return 'PORT_DEFECT', (f'The outputs differ and no approved {legacy} behaviour reproduces the {legacy} report. '
                           'Rules present in the input do not explain it.')
