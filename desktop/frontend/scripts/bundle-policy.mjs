export function packageNameOfBundleInput(inputPath) {
  const marker = 'node_modules/';
  const markerIndex = inputPath.lastIndexOf(marker);
  if (markerIndex === -1) {
    return undefined;
  }
  const segments = inputPath.slice(markerIndex + marker.length).split('/');
  return segments[0].startsWith('@') ? `${segments[0]}/${segments[1]}` : segments[0];
}

export function findBundleViolations(bundleInputPaths, policy) {
  const forbiddenPackageNames = new Set(
    policy.exceptions
      .filter((exception) => exception.tree === 'production')
      .map((exception) => exception.packageName),
  );
  return bundleInputPaths
    .map((inputPath) => ({ inputPath, packageName: packageNameOfBundleInput(inputPath) }))
    .filter((input) => forbiddenPackageNames.has(input.packageName));
}
