const { spawn, execSync } = require('child_process');
const http = require('http');
const path = require('path');

const p = spawn('agara_cursor_setup\\Agara\\venv\\Scripts\\python.exe', [
    'agara_cursor_setup\\Agara\\manage.py',
    'runserver',
    '[::1]:8000',
    '--noreload'
], { stdio: 'pipe' });

p.stdout.on('data', d => console.log('Django stdout:', d.toString().trim()));
p.stderr.on('data', d => console.log('Django stderr:', d.toString().trim()));

function wait(ms) { return new Promise(r => setTimeout(r, ms)); }

async function main() {
    console.log('Waiting for Django on [::1]:8000...');
    for (let i = 0; i < 15; i++) {
        await wait(1000);
        try {
            const res = await new Promise((resolve, reject) => {
                const req = http.request({
                    hostname: '::1',
                    port: 8000,
                    path: '/api/',
                    method: 'GET',
                    family: 6,
                    headers: { 'Host': 'localhost:8000' },
                    timeout: 2000
                }, r => {
                    resolve(r.statusCode);
                });
                req.on('error', reject);
                req.on('timeout', () => { req.destroy(); reject(new Error('timeout')); });
                req.end();
            });
            console.log(`[Attempt ${i + 1}] DJANGO STATUS: ${res}`);
            if (res === 200) {
                console.log('SUCCESS: Django connected on IPv6 loopback [::1]:8000!');
                break;
            }
        } catch (e) {
            console.log(`[Attempt ${i + 1}] Error: ${e.message}`);
        }
    }
    try { execSync(`taskkill /F /T /PID ${p.pid}`, { stdio: 'ignore' }); } catch {}
}

main();
