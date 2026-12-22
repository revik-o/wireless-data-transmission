import { fileURLToPath } from 'node:url';
import { DESIGN_SYSTEM_DIRECTORY } from './design-system-package.mjs';

export const repositoryRoot = fileURLToPath(new URL('../../../', import.meta.url));

export const tokensSourcePath = `${repositoryRoot}design/tokens.json`;

const relativeOutputTargets = [
  {
    name: 'desktop',
    buildPath: 'desktop/frontend/src/',
    files: [
      { destination: 'design-tokens.scss', format: 'wdt/scss/custom-properties' },
      { destination: 'design-fonts.scss', format: 'wdt/scss/font-faces' },
    ],
  },
  {
    name: 'android-modern',
    buildPath: DESIGN_SYSTEM_DIRECTORY,
    files: [{ destination: 'WdtDesignTokens.kt', format: 'wdt/compose/token-object' }],
  },
  {
    name: 'android-modern-resources',
    buildPath: 'android/ui-modern/src/main/res/',
    files: [{ destination: 'values/design_tokens_colors.xml', format: 'wdt/android/colors' }],
  },
  {
    name: 'android-legacy',
    buildPath: 'android/ui-legacy/src/main/res/',
    files: [
      { destination: 'values/design_tokens_colors.xml', format: 'wdt/android/colors' },
      { destination: 'values/design_tokens_dimensions.xml', format: 'wdt/android/dimensions' },
      {
        destination: 'values/design_tokens_text_appearances.xml',
        format: 'wdt/android/text-appearances',
      },
      {
        destination: 'values-v21/design_tokens_text_appearances.xml',
        format: 'wdt/android/text-appearances-with-letter-spacing',
      },
    ],
  },
];

export function resolveOutputTargets(rootDirectory) {
  return relativeOutputTargets.map((target) => ({
    ...target,
    buildPath: `${rootDirectory}${target.buildPath}`,
  }));
}

export function listOutputPaths() {
  return relativeOutputTargets.flatMap((target) =>
    target.files.map((file) => `${target.buildPath}${file.destination}`),
  );
}
