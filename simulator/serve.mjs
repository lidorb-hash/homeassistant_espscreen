// The simulator's page, for this computer alone: the files of simulator/ and the built preview, and nothing else of the
// repository (docs/SIMULATOR.md, "The page"). Proven by simulator/test_serve.mjs.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.bin': 'application/octet-stream' };
const OPEN = [`simulator${sep}`, `web${sep}src${sep}wasm${sep}`];

export function serve(port = 8123) {
  const server = createServer(async (request, response) => {
    try {
      const { pathname } = new URL(request.url, 'http://here');
      const path = pathname === '/' ? join('simulator', 'ui', 'index.html') : normalize(decodeURIComponent(pathname).slice(1));
      const type = TYPES[extname(path)];
      if (!type || !OPEN.some((folder) => path.startsWith(folder))) throw new Error('not served');
      const file = await readFile(join(ROOT, path));
      response.writeHead(200, { 'content-type': type, 'cache-control': 'no-store' }).end(file);
    } catch { response.writeHead(404).end('Not found'); }
  });
  return new Promise((done, failed) => { server.on('error', failed); server.listen(port, '127.0.0.1', () => done(server)); });
}
