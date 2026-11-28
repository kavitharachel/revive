// REVIVE legacy JavaScript runner (generic; used by engine/node_oracle.py).
//
// Usage: node engine/node_runner.js <legacy-file.js> <entry-function>
// Reads one JSON request per line on stdin: {"id": n, "records": [...]}.
// Writes one JSON reply per line: {"id": n, "lines": [...] | null, "error": "..." | null}.
//
// Each request runs the legacy file in a FRESH vm context (no require, no process, no timers,
// no globals carried over between requests) with a 2 s timeout. Only files inside the repository
// are ever passed in (the Python side resolves the path from the pair registry, never a request).
'use strict';
const fs = require('fs');
const vm = require('vm');
const readline = require('readline');

const [file, entry] = process.argv.slice(2);
const source = fs.readFileSync(file, 'utf8');
const script = new vm.Script(source + `\n;__revive_result__ = ${entry}(__revive_input__);`, {filename: file});

const rl = readline.createInterface({input: process.stdin, terminal: false});
rl.on('line', (line) => {
  let req;
  try { req = JSON.parse(line); } catch (e) { return; }
  let reply;
  try {
    const ctx = vm.createContext({__revive_input__: req.records.slice(), __revive_result__: null},
                                 {codeGeneration: {strings: false, wasm: false}});
    script.runInContext(ctx, {timeout: 2000});
    const out = ctx.__revive_result__;
    if (!Array.isArray(out)) throw new Error('entry did not return an array of lines');
    reply = {id: req.id, lines: out.map(String), error: null};
  } catch (e) {
    reply = {id: req.id, lines: null, error: (e && e.name ? e.name : 'Error') + ': ' + (e && e.message ? e.message : String(e))};
  }
  process.stdout.write(JSON.stringify(reply) + '\n');
});
