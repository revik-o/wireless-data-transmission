const REGISTRY_PREFIX = 'https://registry.npmjs.org/';

export function findSourceViolations(lockfile) {
  const violations = [];
  for (const [lockPath, entry] of Object.entries(lockfile.packages)) {
    if (lockPath === '' || entry.link === true || entry.inBundle === true) {
      continue;
    }
    if (!lockPath.includes('node_modules/')) {
      continue;
    }
    if (typeof entry.resolved !== 'string' || !entry.resolved.startsWith(REGISTRY_PREFIX)) {
      violations.push({ lockPath, problem: `resolved is ${entry.resolved ?? 'missing'}` });
    } else if (typeof entry.integrity !== 'string' || entry.integrity === '') {
      violations.push({ lockPath, problem: 'integrity is missing' });
    }
  }
  return violations;
}
