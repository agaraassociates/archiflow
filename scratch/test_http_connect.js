const http = require('http');

function test(host, port, path, family) {
    return new Promise((resolve) => {
        console.log(`Testing host=${host}:${port}${path} (family=${family || 'auto'})...`);
        const req = http.request({
            host,
            port,
            path,
            family,
            method: 'GET',
            timeout: 2000
        }, res => {
            console.log(`  -> SUCCESS! STATUS: ${res.statusCode}`);
            resolve(res.statusCode);
        });
        req.on('timeout', () => {
            console.log('  -> TIMEOUT');
            req.destroy();
            resolve(null);
        });
        req.on('error', err => {
            console.log(`  -> ERROR: ${err.code} (${err.message})`);
            resolve(null);
        });
        req.end();
    });
}

async function main() {
    console.log('--- Testing Vite (Port 5173) ---');
    await test('localhost', 5173, '/', 6);
    await test('localhost', 5173, '/', 4);
    await test('127.0.0.1', 5173, '/', 4);
    await test('::1', 5173, '/', 6);
}

main();
