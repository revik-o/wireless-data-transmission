export function parseLicenseExpression(expression) {
  const tokens = expression.match(/\(|\)|[^\s()]+/g) ?? [];
  let position = 0;

  function parseDisjunction() {
    const alternatives = [parseConjunction()];
    while (tokens[position] === 'OR') {
      position += 1;
      alternatives.push(parseConjunction());
    }
    return alternatives.length === 1 ? alternatives[0] : { operator: 'OR', operands: alternatives };
  }

  function parseConjunction() {
    const requirements = [parseTerm()];
    while (tokens[position] === 'AND') {
      position += 1;
      requirements.push(parseTerm());
    }
    return requirements.length === 1
      ? requirements[0]
      : { operator: 'AND', operands: requirements };
  }

  function parseTerm() {
    const token = tokens[position];
    if (token === undefined || token === ')' || token === 'OR' || token === 'AND') {
      throw new Error(`Unexpected token in license expression "${expression}"`);
    }
    position += 1;
    if (token === '(') {
      const inner = parseDisjunction();
      if (tokens[position] !== ')') {
        throw new Error(`Missing closing parenthesis in license expression "${expression}"`);
      }
      position += 1;
      return inner;
    }
    if (tokens[position] === 'WITH') {
      const exception = tokens[position + 1];
      position += 2;
      return { license: `${token} WITH ${exception}` };
    }
    return { license: token };
  }

  const parsed = parseDisjunction();
  if (position !== tokens.length) {
    throw new Error(`Unexpected token in license expression "${expression}"`);
  }
  return parsed;
}

export function isExpressionAllowed(expression, allowedLicenses) {
  const allowed = new Set(allowedLicenses);
  function satisfies(node) {
    if (node.license !== undefined) {
      return allowed.has(node.license);
    }
    return node.operator === 'OR' ? node.operands.some(satisfies) : node.operands.every(satisfies);
  }
  return satisfies(parseLicenseExpression(expression));
}

export function packageNameOf(lockPath) {
  const marker = 'node_modules/';
  return lockPath.slice(lockPath.lastIndexOf(marker) + marker.length);
}

export function findViolations(lockfile, policy) {
  const shippedLicenses = policy.shippedLicenses;
  const buildAndTestLicenses = [...shippedLicenses, ...policy.buildAndTestExtraLicenses];
  const violations = [];
  for (const [lockPath, entry] of Object.entries(lockfile.packages)) {
    if (lockPath === '') {
      continue;
    }
    const packageName = packageNameOf(lockPath);
    const tree = entry.dev === true ? 'development' : 'production';
    const license = entry.license;
    if (typeof license !== 'string') {
      violations.push({ packageName, version: entry.version, tree, license: 'none declared' });
      continue;
    }
    const allowedLicenses = tree === 'production' ? shippedLicenses : buildAndTestLicenses;
    const excepted = policy.exceptions.some(
      (exception) =>
        exception.packageName === packageName &&
        exception.license === license &&
        exception.tree === tree,
    );
    if (!excepted && !isExpressionAllowed(license, allowedLicenses)) {
      violations.push({ packageName, version: entry.version, tree, license });
    }
  }
  return violations;
}
