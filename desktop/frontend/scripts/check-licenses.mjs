import { readFile } from 'node:fs/promises';
import { findViolations } from './license-policy.mjs';
import { findSourceViolations } from './lock-source-policy.mjs';

const [lockfilePath = 'package-lock.json', policyPath = 'license-policy.json'] =
  process.argv.slice(2);

const lockfile = JSON.parse(await readFile(lockfilePath, 'utf8'));
const policy = JSON.parse(await readFile(policyPath, 'utf8'));
const violations = findViolations(lockfile, policy);

const sourceViolations = findSourceViolations(lockfile);

if (sourceViolations.length > 0) {
  const lines = sourceViolations.map((violation) => `${violation.lockPath}: ${violation.problem}`);
  console.error(`Packages not pinned to the npm registry in ${lockfilePath}:\n${lines.join('\n')}`);
  process.exit(1);
}

if (violations.length > 0) {
  const lines = violations.map(
    (violation) =>
      `${violation.packageName}@${violation.version} (${violation.tree} tree): ${violation.license}`,
  );
  console.error(`Licenses outside the policy in ${policyPath}:\n${lines.join('\n')}`);
  process.exit(1);
}

console.log(`All licenses in ${lockfilePath} satisfy ${policyPath}.`);
