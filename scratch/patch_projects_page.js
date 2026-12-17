const fs = require('fs');
const file = 'agara_cursor_setup/frontend_code/src/pages/ProjectsPage.jsx';
let content = fs.readFileSync(file, 'utf8');
content = content.replace(
  'const isCoFounder = rawRole === "co_founder";',
  'const isCoFounder = rawRole === "co_founder" || rawRole === "co-founder" || rawRole === "cofounder";'
);
fs.writeFileSync(file, content, 'utf8');
console.log('Updated isCoFounder to handle hyphenated and non-hyphenated roles');
