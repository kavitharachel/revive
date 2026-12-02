# K1 transcript: evidence-grounded answer for sealed card 15

**Provenance (read this first)**
- Date: 2026-12-02. Written in a Kiro Crew chat. At that time the gateway had two KAS processes running
  (`engines\kas\0.66.33\...\acp-server.js`, started 07:23 IST, children of the gateway `python.exe`).
  That shows the KAS backend was running. It does not show which engine produced each message, and no session id was available.
- The tools were **not** called by a Kiro MCP client. `.kiro/settings/mcp.json` was created in this session,
  and this session's tool list did not include the `revive` tools. The calls below were made by
  `python scripts/mcp_probe.py 15 2026`, which speaks real MCP JSON-RPC over stdio to `python -m revive_mcp.server`.
- To get a Kiro-client transcript: reload MCP servers in a Kiro session rooted at `revive`, ask the question, and replace this file.

## Question 1: "Is COBOL sealed card 15 safe to release? Why?"

Tool calls (names + arguments):
1. `tools/list` -> list_pairs, list_cards, get_evidence, run_card, get_case
2. `run_card {"pair": "cobol-python", "card_id": "15", "seed": 2026}`
3. `get_case {"run_id": "challenge-results-mcp-20261202T022128Z-card-15-s2026-cobol-python", "case_no": 1}`

Answer (only from those results):

**No. Card 15 is not safe to release. Verdict: PORT_DEFECT.**
Run `challenge-results-mcp-20261202T022128Z-card-15-s2026-cobol-python`, code fingerprint
`66e76d9e1532938097af57bad8a29a759c14052f8a44d7da1310e303220cf7f7`.
- It passes all the golden tests (`golden_all_pass: true`), yet the live comparison found a difference at case 5 of 5.
- The shrunk input is two records: one invoice header (`H204072CUSTOMER ...`) and one item line (`IITEM ... 000333333333`).
- No declared, approved behaviour explains the difference (`verdict_reason`).

## Question 2: "What is the business impact?"

From the same run, case 1, money rows read from the two reports:

| Field | COBOL (legacy) | Port | Port minus COBOL |
|---|---|---|---|
| grand_total | 999999.99 | 0.00 | **-999999.99** |
| invoice_count | 1 | 0 | **-1** |

For this input the port drops the whole invoice: it is not billed and not counted. Billing is short by 999,999.99.
This is one minimal case. It does not measure how often it happens on real data. Not verified: anything else.
