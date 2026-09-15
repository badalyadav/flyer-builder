const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { createArtworkResponse } = require('./api/generate-artwork/service');

const projectRoot = __dirname;
const port = Number(process.env.PORT || 8787);
const host = '127.0.0.1';
const maximumBodySize = 32 * 1024;

const mimeTypes = {
  '.css': 'text/css; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
};

function loadLocalEnvironment() {
  const environmentPath = path.join(projectRoot, '.env');
  if (!fs.existsSync(environmentPath)) return;

  const values = fs.readFileSync(environmentPath, 'utf8').split(/\r?\n/);
  values.forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) return;
    const separator = trimmed.indexOf('=');
    if (separator < 1) return;
    const name = trimmed.slice(0, separator).trim();
    if (name !== 'OPENAI_API_KEY' || process.env[name]) return;
    let value = trimmed.slice(separator + 1).trim();
    if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
      value = value.slice(1, -1);
    }
    process.env[name] = value;
  });
}

function writeJson(response, status, body, headers = {}) {
  response.writeHead(status, {
    'Cache-Control': 'no-store',
    'Content-Type': 'application/json; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    ...headers,
  });
  response.end(JSON.stringify(body));
}

function readJsonBody(request) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    request.on('data', (chunk) => {
      size += chunk.length;
      if (size > maximumBodySize) {
        reject(Object.assign(new Error('Request body is too large.'), { status: 413 }));
        request.destroy();
        return;
      }
      chunks.push(chunk);
    });
    request.on('end', () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));
      } catch {
        reject(Object.assign(new Error('A valid JSON request body is required.'), { status: 400 }));
      }
    });
    request.on('error', reject);
  });
}

function staticFilePath(requestPath) {
  let decodedPath;
  try {
    decodedPath = decodeURIComponent(requestPath);
  } catch {
    return null;
  }
  if (decodedPath === '/') return path.join(projectRoot, 'index.html');
  const allowed = /^\/(?:app\.js|studio-config\.js|studio\.css|assets\/[a-zA-Z0-9_./-]+|examples\/[a-zA-Z0-9_ .-]+\.(?:jpg|jpeg|png|webp)|data\/calendar-events\.generated\.js)$/;
  if (!allowed.test(decodedPath) || decodedPath.includes('..')) return null;
  const resolved = path.resolve(projectRoot, decodedPath.slice(1));
  return resolved.startsWith(`${projectRoot}${path.sep}`) ? resolved : null;
}

function serveStatic(requestPath, response) {
  const filePath = staticFilePath(requestPath);
  if (!filePath || !fs.existsSync(filePath) || !fs.statSync(filePath).isFile()) {
    writeJson(response, 404, { error: 'Not found.' });
    return;
  }

  response.writeHead(200, {
    'Cache-Control': 'no-cache',
    'Content-Type': mimeTypes[path.extname(filePath).toLowerCase()] || 'application/octet-stream',
    'Content-Security-Policy': "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'",
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
  });
  fs.createReadStream(filePath).pipe(response);
}

async function handleRequest(request, response) {
  const url = new URL(request.url, `http://${host}:${port}`);
  if (request.method === 'GET' && url.pathname === '/api/health') {
    writeJson(response, 200, {
      localOnly: true,
      openAiConfigured: Boolean(String(process.env.OPENAI_API_KEY || '').trim()),
    });
    return;
  }

  if (request.method === 'POST' && url.pathname === '/api/generate-artwork') {
    let body;
    try {
      body = await readJsonBody(request);
    } catch (error) {
      writeJson(response, error.status || 400, { error: error.message });
      return;
    }

    const result = await createArtworkResponse({
      body,
      env: process.env,
      fetchImpl: fetch,
    });
    writeJson(response, result.status, result.body, result.headers);
    return;
  }

  if (request.method !== 'GET' && request.method !== 'HEAD') {
    writeJson(response, 405, { error: 'Method not allowed.' }, { Allow: 'GET, HEAD, POST' });
    return;
  }
  serveStatic(url.pathname, response);
}

function startServer() {
  loadLocalEnvironment();
  const server = http.createServer((request, response) => {
    handleRequest(request, response).catch((error) => {
      console.error('Local server request failed:', error.message);
      if (!response.headersSent) writeJson(response, 500, { error: 'The local server could not complete the request.' });
      else response.end();
    });
  });
  server.listen(port, host, () => {
    const keyStatus = process.env.OPENAI_API_KEY ? 'configured' : 'not configured';
    console.log(`Flyer Studio: http://${host}:${port}`);
    console.log(`OpenAI key: ${keyStatus}`);
    console.log('This server accepts connections only from this computer.');
  });
  return server;
}

if (require.main === module) startServer();

module.exports = { handleRequest, loadLocalEnvironment, startServer, staticFilePath };
