const { spawn, execSync } = require('child_process');
const http = require('http');

function wait(ms) { return new Promise(r => setTimeout(r, ms)); }

function fetchHttp(url, headers = {}) {
    return new Promise((resolve, reject) => {
        const u = new URL(url);
        const req = http.request({
            hostname: u.hostname,
            port: u.port,
            path: u.pathname + u.search,
            method: 'GET',
            headers
        }, res => {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => resolve({ statusCode: res.statusCode, headers: res.headers, body: data }));
        });
        req.on('error', reject);
        req.end();
    });
}

async function test() {
    console.log('Spawning Django...');
    const djangoProc = spawn('agara_cursor_setup\\Agara\\venv\\Scripts\\python.exe', [
        'agara_cursor_setup\\Agara\\manage.py',
        'runserver',
        '127.0.0.1:8000',
        '--noreload'
    ], { stdio: 'pipe' });

    djangoProc.stdout.on('data', d => console.log('Django stdout:', d.toString()));
    djangoProc.stderr.on('data', d => console.log('Django stderr:', d.toString()));
    djangoProc.on('error', e => console.log('Django spawn error:', e));

    console.log('Spawning Vite...');
    const viteProc = spawn('cmd.exe', [
        '/c',
        'npm',
        '--prefix',
        'agara_cursor_setup\\frontend_code',
        'run',
        'dev',
        '--',
        '--host',
        '127.0.0.1',
        '--port',
        '5173'
    ], { stdio: 'pipe' });

    viteProc.stdout.on('data', d => console.log('Vite stdout:', d.toString()));
    viteProc.stderr.on('data', d => console.log('Vite stderr:', d.toString()));
    viteProc.on('error', e => console.log('Vite spawn error:', e));

    for (let i = 0; i < 15; i++) {
        await wait(1000);
        try {
            const dj = await fetchHttp('http://127.0.0.1:8000/api/');
            console.log(`[${i}] Django status:`, dj.statusCode);
        } catch (e) {
            console.log(`[${i}] Django error:`, e.message);
        }
        try {
            const vt = await fetchHttp('http://127.0.0.1:5173/');
            console.log(`[${i}] Vite status:`, vt.statusCode);
        } catch (e) {
            console.log(`[${i}] Vite error:`, e.message);
        }
    }

    try { execSync(`taskkill /F /T /PID ${djangoProc.pid}`, { stdio: 'ignore' }); } catch {}
    try { execSync(`taskkill /F /T /PID ${viteProc.pid}`, { stdio: 'ignore' }); } catch {}
}

test();

