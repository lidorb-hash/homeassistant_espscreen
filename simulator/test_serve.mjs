// The simulator's page is there, and nothing beside it is.
import assert from 'node:assert/strict';
import { serve } from './serve.mjs';

const server = await serve(0), at = `http://127.0.0.1:${server.address().port}`;
const status = async (path) => { const r = await fetch(at + path); await r.arrayBuffer(); return r.status; };
assert.equal(await status('/'), 200);
for (const path of ['/simulator/ui/app.mjs', '/simulator/engine.mjs', '/simulator/boards.json', '/web/src/wasm/renderer.json']) assert.equal(await status(path), 200, path);
for (const path of ['/checkout/secrets.yaml', '/simulator/%2e%2e/checkout/secrets.yaml', '/web/src/wasm/..%2f..%2fpackage.json', '/AGENTS.md', '/simulator/nothing.mjs', '/simulator/%zz.mjs']) assert.equal(await status(path), 404, path);
server.close();
console.log('simulator page: ok');
