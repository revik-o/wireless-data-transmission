import { readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { findBundleViolations } from './bundle-policy.mjs';

const [outputDirectory = 'dist/wdt-frontend', policyPath = 'license-policy.json'] =
  process.argv.slice(2);

const policy = JSON.parse(await readFile(policyPath, 'utf8'));
const statisticsFileNames = (await readdir(outputDirectory)).filter((fileName) =>
  fileName.endsWith('-stats.json'),
);

if (statisticsFileNames.length === 0) {
  console.error(`No *-stats.json in ${outputDirectory}. Build with ng build --stats-json.`);
  process.exit(1);
}

const violations = [];
for (const fileName of statisticsFileNames) {
  const statistics = JSON.parse(await readFile(join(outputDirectory, fileName), 'utf8'));
  violations.push(...findBundleViolations(Object.keys(statistics.inputs), policy));
}

if (violations.length > 0) {
  const lines = violations.map((violation) => `${violation.packageName}: ${violation.inputPath}`);
  console.error(
    `Bundle inputs inside packages that the production tree only tolerates as an exception:\n${lines.join('\n')}`,
  );
  process.exit(1);
}

console.log(`No bundle input of ${outputDirectory} lies in a production tree exception.`);
