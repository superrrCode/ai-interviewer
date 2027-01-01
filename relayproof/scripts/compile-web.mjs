import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
mkdirSync('build',{recursive:true});
writeFileSync('build/app.js',stripTypeScriptTypes(readFileSync('web/app.ts','utf8'),{mode:'strip'}));

writeFileSync("build/release.js",stripTypeScriptTypes(readFileSync("web/release.ts","utf8"),{mode:"strip"}));
