const { spawn, execSync } = require('child_process');
const http = require('http');
const fs = require('fs');
const path = require('path');

const ARTIFACT_DIR = 'C:\\Users\\Admin\\.gemini\\antigravity\\brain\\fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const USER_DATA_DIR = path.join(ARTIFACT_DIR, 'scratch', 'chrome-projects-profile');

const FOUNDER_TOKEN = '6d831939d05e808ebc045dc7da21b47da46deb38';

const results = {
    founder_completed_tab_loaded: false,
    baseline_completed_projects_rendered: false,
    founder_delete_permanently_present: false,
    move_to_completed_dialog_opened: false,
    project_moved_to_completed: false,
    permanent_delete_dialog_opened: false,
    project_permanently_deleted: false,
    cofounder_completed_tab_rendered: false,
    cofounder_delete_button_hidden: false,
    client_completed_tab_hidden: false,
    client_complete_buttons_hidden: false,
    client_new_project_hidden: false,
    baseline_database_intact: false,
};

function wait(ms) {
    return new Promise(r => setTimeout(r, ms));
}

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

function terminateProcess(proc) {
    if (!proc) return;
    try {
        if (proc.stdout) proc.stdout.destroy();
        if (proc.stderr) proc.stderr.destroy();
        if (proc.stdin) proc.stdin.destroy();
    } catch {}
    try {
        proc.kill();
    } catch {}
    try {
        execSync(`taskkill /F /T /PID ${proc.pid}`, { stdio: 'ignore' });
    } catch {}
}

class CDP {
    constructor(wsUrl) {
        this.ws = new globalThis.WebSocket(wsUrl);
        this.id = 1;
        this.pending = new Map();
        this.events = new Map();

        this.ready = new Promise((resolve, reject) => {
            this.ws.onopen = resolve;
            this.ws.onerror = reject;
        });

        this.ws.onmessage = (msg) => {
            const data = JSON.parse(msg.data);
            if (data.id && this.pending.has(data.id)) {
                const { resolve, reject } = this.pending.get(data.id);
                this.pending.delete(data.id);
                if (data.error) reject(data.error);
                else resolve(data.result);
            } else if (data.method) {
                const handlers = this.events.get(data.method) || [];
                handlers.forEach(h => h(data.params));
            }
        };
    }

    send(method, params = {}) {
        const id = this.id++;
        return new Promise((resolve, reject) => {
            this.pending.set(id, { resolve, reject });
            this.ws.send(JSON.stringify({ id, method, params }));
        });
    }

    async evaluate(expression) {
        const res = await this.send('Runtime.evaluate', {
            expression,
            returnByValue: true,
            awaitPromise: true
        });
        if (res?.exceptionDetails) {
            const desc = res.exceptionDetails.exception?.description || res.exceptionDetails.text;
            throw new Error(`Browser Eval Error: ${desc}`);
        }
        return res?.result?.value;
    }

    async click(selector) {
        const coords = await this.evaluate(`(() => {
            const el = document.querySelector(${JSON.stringify(selector)});
            if (!el) return null;
            el.scrollIntoView({ block: 'center', inline: 'center' });
            const rect = el.getBoundingClientRect();
            return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
        })()`);
        if (!coords) throw new Error(`Cannot click: element not found: ${selector}`);

        await this.send('Input.dispatchMouseEvent', {
            type: 'mousePressed',
            x: coords.x,
            y: coords.y,
            button: 'left',
            clickCount: 1
        });
        await wait(50);
        await this.send('Input.dispatchMouseEvent', {
            type: 'mouseReleased',
            x: coords.x,
            y: coords.y,
            button: 'left',
            clickCount: 1
        });
    }

    async screenshot(name) {
        const res = await this.send('Page.captureScreenshot', { format: 'png' });
        const filePath = path.join(ARTIFACT_DIR, name);
        fs.writeFileSync(filePath, Buffer.from(res.data, 'base64'));
        console.log(`  [Screenshot saved] ${name}`);
        return filePath;
    }

    close() {
        try { this.ws.close(); } catch {}
    }
}

async function waitForSelector(cdp, selector, timeoutMs = 25000, pollIntervalMs = 250) {
    const startTime = Date.now();
    while (Date.now() - startTime < timeoutMs) {
        const found = await cdp.evaluate(`(() => {
            const el = document.querySelector(${JSON.stringify(selector)});
            if (!el) return false;
            const style = window.getComputedStyle(el);
            if (style.display === 'none' || style.visibility === 'hidden') return false;
            return true;
        })()`);
        if (found) return true;
        await wait(pollIntervalMs);
    }
    const currentUrl = await cdp.evaluate(`window.location.href`).catch(() => 'unknown');
    throw new Error(`Timeout waiting for selector: "${selector}" after ${timeoutMs}ms (currentUrl: ${currentUrl})`);
}

async function waitForSelectorGone(cdp, selector, timeoutMs = 25000, pollIntervalMs = 250) {
    const startTime = Date.now();
    while (Date.now() - startTime < timeoutMs) {
        const gone = await cdp.evaluate(`(() => {
            const el = document.querySelector(${JSON.stringify(selector)});
            if (!el) return true;
            const style = window.getComputedStyle(el);
            return style.display === 'none' || style.visibility === 'hidden';
        })()`);
        if (gone) return true;
        await wait(pollIntervalMs);
    }
    throw new Error(`Timeout waiting for selector to disappear: "${selector}" after ${timeoutMs}ms`);
}

function runDb(action, arg) {
    const cmd = `agara_cursor_setup\\Agara\\venv\\Scripts\\python.exe scratch\\db_helper.py ${action} ${arg || ''}`;
    return execSync(cmd, { encoding: 'utf8' }).trim();
}

async function main() {
    let djangoProc, viteProc, chromeProc, cdp;
    let createdTempId = null;

    console.log('='.repeat(70));
    console.log('ARCHIFLOW COMPLETED PROJECTS — BROWSER E2E VERIFICATION');
    console.log('='.repeat(70));

    try {
        // 1. Start Django backend
        console.log('[1/8] Starting Django backend on 127.0.0.1:8000...');
        djangoProc = spawn('agara_cursor_setup\\Agara\\venv\\Scripts\\python.exe', [
            'agara_cursor_setup\\Agara\\manage.py',
            'runserver',
            '127.0.0.1:8000',
            '--noreload'
        ], { stdio: 'pipe' });

        // 2. Start Vite dev server
        console.log('[2/8] Starting Vite frontend on 127.0.0.1:5173...');
        viteProc = spawn('cmd.exe', [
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

        // Wait for both servers
        console.log('[Wait] Waiting for Django and Vite to become responsive...');
        let serversReady = false;
        for (let i = 0; i < 30; i++) {
            await wait(1000);
            try {
                const resDjango = await fetchHttp('http://127.0.0.1:8000/api/', { 'Authorization': `Token ${FOUNDER_TOKEN}` });
                const resVite = await fetchHttp('http://127.0.0.1:5173/');
                if ((resDjango.statusCode === 200 || resDjango.statusCode === 404 || resDjango.statusCode === 401) && resVite.statusCode === 200) {
                    serversReady = true;
                    console.log(`[Ready] Both servers responsive on attempt ${i + 1} (Django: ${resDjango.statusCode}, Vite: ${resVite.statusCode})!`);
                    break;
                }
            } catch {
                process.stdout.write('.');
            }
        }
        if (!serversReady) throw new Error('Servers failed to initialize within 30s');

        // 3. Launch Chrome with CDP
        console.log('\n[3/8] Launching Headless Chrome with CDP...');
        try { fs.rmSync(USER_DATA_DIR, { recursive: true, force: true }); } catch {}
        fs.mkdirSync(USER_DATA_DIR, { recursive: true });

        chromeProc = spawn(CHROME_PATH, [
            '--headless=new',
            '--remote-debugging-port=9222',
            '--disable-extensions',
            `--user-data-dir=${USER_DATA_DIR}`,
            '--no-first-run',
            '--no-default-browser-check',
            '--window-size=1440,900',
            'about:blank'
        ]);

        let targets = null;
        for (let i = 0; i < 20; i++) {
            await wait(500);
            try {
                targets = await new Promise((resolve, reject) => {
                    const req = http.get('http://127.0.0.1:9222/json/list', res => {
                        let d = '';
                        res.on('data', c => d += c);
                        res.on('end', () => resolve(JSON.parse(d)));
                    });
                    req.on('error', reject);
                });
                if (Array.isArray(targets) && targets.length > 0) {
                    console.log(`[Chrome] Debugger attached on attempt ${i + 1}`);
                    break;
                }
            } catch {}
        }
        if (!targets) throw new Error('Chrome failed to open remote debugging port 9222 within 10s');

        const target = targets.find(t => t.type === 'page' && !t.url.startsWith('chrome-extension')) || targets[0];
        cdp = new CDP(target.webSocketDebuggerUrl);
        await cdp.ready;
        console.log('[CDP] Connected to Chrome DevTools Protocol!');

        await cdp.send('Page.enable');
        await cdp.send('DOM.enable');
        await cdp.send('Runtime.enable');

        // 4. Inject Founder Auth Session
        console.log('\n[4/8] Seeding Founder Auth Session into localStorage...');
        await cdp.send('Page.navigate', { url: 'http://127.0.0.1:5173/' });
        await wait(1500);

        await cdp.evaluate(`(() => {
            localStorage.setItem('agara_api_token', '${FOUNDER_TOKEN}');
            localStorage.setItem('agara_auth_user', JSON.stringify({
                id: 4,
                email: 'agaraassociates@gmail.com',
                name: 'Agara Associates',
                role: 'founder',
                isStaff: true,
                isSuperuser: true,
                restrictions: {}
            }));
            document.cookie = "archiflow_session=authenticated; Path=/; SameSite=Lax";
            return true;
        })()`);

        // -------------------------------------------------------------
        // WORKFLOW 1: Founder View - Active & Completed Projects
        // -------------------------------------------------------------
        console.log('\n--- WORKFLOW 1: Founder Projects Page & Completed Tab ---');
        await cdp.send('Page.navigate', { url: 'http://127.0.0.1:5173/app/projects' });
        await waitForSelectorGone(cdp, '.protected-route__spinner', 30000);
        await waitForSelector(cdp, '.projects-page', 30000);
        await waitForSelector(cdp, '[data-testid="tab-completed-projects"]', 15000);
        await wait(1000);

        // Click Completed tab
        console.log('  [Action] Clicking Completed tab...');
        await cdp.click('[data-testid="tab-completed-projects"]');
        await wait(1200);

        const completedCardsInfo = await cdp.evaluate(`(() => {
            const cards = Array.from(document.querySelectorAll('.projects-page__recycle-card'));
            return cards.map(c => ({
                title: c.querySelector('.projects-page__recycle-name')?.innerText?.trim() || '',
                hasDeleteBtn: Boolean(c.querySelector('[data-testid^="permanent-delete-project-btn-"]')),
                deleteBtnTestId: c.querySelector('[data-testid^="permanent-delete-project-btn-"]')?.getAttribute('data-testid') || ''
            }));
        })()`);

        console.log(`[Workflow 1] Found ${completedCardsInfo.length} completed projects:`, completedCardsInfo.map(c => c.title));
        const titles = completedCardsInfo.map(c => c.title);
        const hasEmerald = titles.some(t => t.includes('Emerald Retail Flagship'));
        const hasGreenLeaf = titles.some(t => t.includes('Green Leaf'));
        const hasMehta = titles.some(t => t.includes('Mehta Kitchen Renovation'));
        const allHaveDelete = completedCardsInfo.length === 3 && completedCardsInfo.every(c => c.hasDeleteBtn);

        if (hasEmerald && hasGreenLeaf && hasMehta && allHaveDelete) {
            results.founder_completed_tab_loaded = true;
            results.baseline_completed_projects_rendered = true;
            results.founder_delete_permanently_present = true;
            console.log('  ✓ Baseline completed projects rendered with Delete Permanently buttons.');
        }

        await cdp.screenshot('screenshot_completed_projects_founder.png');

        // -------------------------------------------------------------
        // WORKFLOW 2: Create Temp Project, Move to Completed, and Verify
        // -------------------------------------------------------------
        console.log('\n--- WORKFLOW 2: Move Project to Completed Flow ---');
        const tempIdStr = runDb('create');
        createdTempId = parseInt(tempIdStr, 10);
        console.log(`  [Setup] Created temp project ID: ${createdTempId}`);

        // Navigate / refresh to reload active projects list with the new project
        await cdp.send('Page.navigate', { url: 'http://127.0.0.1:5173/app/projects' });
        await waitForSelectorGone(cdp, '.protected-route__spinner', 30000);
        await waitForSelector(cdp, '.projects-page', 30000);
        await wait(1200);

        // Verify active card exists
        const completeBtnSelector = `[data-testid="complete-project-btn-${createdTempId}"]`;
        await waitForSelector(cdp, completeBtnSelector, 15000);
        console.log(`  [Action] Found active card. Clicking Move to Completed checkmark button (${completeBtnSelector})...`);
        await cdp.click(completeBtnSelector);
        await wait(500);

        // Verify confirmation dialog
        await waitForSelector(cdp, '[data-testid="complete-confirm-dialog"]', 10000);
        results.move_to_completed_dialog_opened = true;
        console.log('  ✓ Move to Completed confirmation dialog visible.');
        await cdp.screenshot('screenshot_project_move_to_completed_dialog.png');

        // Confirm Move
        console.log('  [Action] Confirming Move to Completed in dialog...');
        await cdp.click('[data-testid="confirm-complete-btn"]');
        await waitForSelectorGone(cdp, '[data-testid="complete-confirm-dialog"]', 10000);
        await wait(1000);

        // Navigate to Completed tab
        console.log('  [Action] Navigating to Completed tab to verify completion update...');
        await cdp.click('[data-testid="tab-completed-projects"]');
        await wait(1200);

        const permDeleteBtnSelector = `[data-testid="permanent-delete-project-btn-${createdTempId}"]`;
        await waitForSelector(cdp, permDeleteBtnSelector, 10000);
        results.project_moved_to_completed = true;
        console.log('  ✓ Temp project moved to Completed tab successfully!');
        await cdp.screenshot('screenshot_project_completed_tab_updated.png');

        // -------------------------------------------------------------
        // WORKFLOW 3: Permanent Delete Flow
        // -------------------------------------------------------------
        console.log('\n--- WORKFLOW 3: Permanent Delete Flow ---');
        console.log(`  [Action] Clicking Delete Permanently button (${permDeleteBtnSelector})...`);
        await cdp.click(permDeleteBtnSelector);
        await wait(500);

        // Verify Permanent Delete dialog
        await waitForSelector(cdp, '[data-testid="permanent-delete-confirm-dialog"]', 10000);
        results.permanent_delete_dialog_opened = true;
        console.log('  ✓ Permanent delete confirmation dialog visible.');
        await cdp.screenshot('screenshot_project_permanent_delete_dialog.png');

        // Confirm Permanent Delete
        console.log('  [Action] Confirming permanent deletion...');
        await cdp.click('[data-testid="confirm-permanent-delete-btn"]');
        await waitForSelectorGone(cdp, '[data-testid="permanent-delete-confirm-dialog"]', 10000);
        await wait(1500);

        // Verify card is gone
        const isCardGone = await cdp.evaluate(`!Boolean(document.querySelector(${JSON.stringify(permDeleteBtnSelector)}))`);
        if (isCardGone) {
            results.project_permanently_deleted = true;
            createdTempId = null;
            console.log('  ✓ Temp project card removed permanently from Completed tab!');
        }

        // -------------------------------------------------------------
        // WORKFLOW 4: Co-Founder RBAC View (No Permanent Delete Button)
        // -------------------------------------------------------------
        console.log('\n--- WORKFLOW 4: Co-Founder RBAC View ---');
        const cofounderToken = runDb('create_cofounder');
        console.log(`  [Setup] Created temp co-founder token: ${cofounderToken}`);

        await cdp.evaluate(`(() => {
            localStorage.setItem('agara_api_token', '${cofounderToken}');
            localStorage.setItem('agara_auth_user', JSON.stringify({
                id: 101,
                email: 'test_cofounder_verify@agara.local',
                name: 'Test Co-Founder',
                role: 'co_founder',
                isStaff: true,
                isSuperuser: false,
                restrictions: { can_permanently_delete_records: false }
            }));
            return true;
        })()`);

        await cdp.send('Page.navigate', { url: 'http://127.0.0.1:5173/app/projects' });
        await waitForSelectorGone(cdp, '.protected-route__spinner', 30000);
        await waitForSelector(cdp, '[data-testid="tab-completed-projects"]', 15000);
        await cdp.click('[data-testid="tab-completed-projects"]');
        await wait(1200);

        const cofounderCards = await cdp.evaluate(`(() => {
            const cards = Array.from(document.querySelectorAll('.projects-page__recycle-card'));
            return {
                count: cards.length,
                deleteBtnsCount: document.querySelectorAll('[data-testid^="permanent-delete-project-btn-"]').length
            };
        })()`);

        console.log(`[Workflow 4] Co-Founder sees ${cofounderCards.count} completed cards and ${cofounderCards.deleteBtnsCount} permanent delete buttons.`);
        if (cofounderCards.count === 3 && cofounderCards.deleteBtnsCount === 0) {
            results.cofounder_completed_tab_rendered = true;
            results.cofounder_delete_button_hidden = true;
            console.log('  ✓ Co-Founder can view Completed tab, but Permanent Delete action is hidden.');
        }
        await cdp.screenshot('screenshot_project_cofounder_no_delete.png');

        // -------------------------------------------------------------
        // WORKFLOW 5: Client Role View (Completed Tab Completely Hidden)
        // -------------------------------------------------------------
        console.log('\n--- WORKFLOW 5: Client Role View ---');
        const clientToken = runDb('create_client');
        console.log(`  [Setup] Created temp client token: ${clientToken}`);

        await cdp.evaluate(`(() => {
            localStorage.setItem('agara_api_token', '${clientToken}');
            localStorage.setItem('agara_auth_user', JSON.stringify({
                id: 202,
                email: 'test_client_verify@agara.local',
                name: 'Test Client',
                role: 'client',
                isStaff: false,
                isSuperuser: false,
                restrictions: {}
            }));
            return true;
        })()`);

        await cdp.send('Page.navigate', { url: 'http://127.0.0.1:5173/app/projects' });
        await waitForSelectorGone(cdp, '.protected-route__spinner', 30000);
        await waitForSelector(cdp, '.projects-page', 30000);
        await wait(1200);

        const clientViewChecks = await cdp.evaluate(`(() => {
            return {
                completedTabPresent: Boolean(document.querySelector('[data-testid="tab-completed-projects"]')),
                newProjectBtnPresent: Boolean(document.querySelector('[data-testid="new-project-btn"]')),
                completeCheckmarkBtnsCount: document.querySelectorAll('[data-testid^="complete-project-btn-"]').length,
                activeCardsCount: document.querySelectorAll('.projects-page__card').length
            };
        })()`);

        console.log('[Workflow 5] Client View Checks:', clientViewChecks);
        if (!clientViewChecks.completedTabPresent &&
            !clientViewChecks.newProjectBtnPresent &&
            clientViewChecks.completeCheckmarkBtnsCount === 0 &&
            clientViewChecks.activeCardsCount > 0) {
            results.client_completed_tab_hidden = true;
            results.client_complete_buttons_hidden = true;
            results.client_new_project_hidden = true;
            console.log('  ✓ Client view strictly enforces RBAC: Completed tab, complete checkmark buttons, and New Project button are completely hidden.');
        }
        await cdp.screenshot('screenshot_project_client_view_no_completed.png');

        // -------------------------------------------------------------
        // WORKFLOW 6: Database Baseline Check
        // -------------------------------------------------------------
        console.log('\n--- WORKFLOW 6: Final Baseline Database Integrity ---');
        runDb('cleanup_users');
        const dbState = runDb('check');
        console.log(`[Workflow 6] Final Database State: ${dbState}`);
        if (dbState.includes('Total=13, Completed=3, Active=8, SoftDeleted=2, Users=5')) {
            results.baseline_database_intact = true;
            console.log('  ✓ Database baseline 100% intact!');
        }

    } catch (err) {
        console.error('\n❌ E2E VERIFICATION FAILED:', err);
        if (cdp) {
            try {
                await cdp.screenshot('screenshot_e2e_error.png');
            } catch {}
        }
    } finally {
        if (createdTempId) {
            try {
                runDb('delete', createdTempId);
                console.log(`[Cleanup] Deleted residual temp project ${createdTempId}`);
            } catch {}
        }
        try {
            runDb('cleanup_users');
        } catch {}
        if (cdp) cdp.close();
        console.log('\n[Cleanup] Terminating Chrome, Vite, and Django...');
        terminateProcess(chromeProc);
        terminateProcess(viteProc);
        terminateProcess(djangoProc);
        console.log('[Cleanup] Done.');

        console.log('\n' + '='.repeat(70));
        console.log('FINAL VERIFICATION RESULTS SUMMARY:');
        console.log('='.repeat(70));
        console.table(results);
    }
}

main();
