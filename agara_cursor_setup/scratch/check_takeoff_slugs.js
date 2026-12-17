import fs from 'fs';

const content = fs.readFileSync('agara_cursor_setup/frontend_code/src/lib/boq/takeoff-templates.js', 'utf-8');
const regex = /f\(\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']\s*,\s*["']([^"']+)["']/g;
let match;
const pairs = new Set();
while ((match = regex.exec(content)) !== null) {
    pairs.add(`${match[4]} -> ${match[5]}`);
}

console.log('Total pairs:', pairs.size);
Array.from(pairs).sort().forEach(p => console.log('  ' + p));

