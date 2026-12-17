const fs = require('fs');
const file = 'agara_cursor_setup/frontend_code/src/pages/ProjectDetailPage.jsx';
let content = fs.readFileSync(file, 'utf8');

content = content.replace(
  'import { getAuthUser } from "@/lib/auth";',
  'import { getAuthUser } from "@/lib/auth/session";'
);

fs.writeFileSync(file, content, 'utf8');
console.log('ProjectDetailPage import updated to @/lib/auth/session');
