import StyleDictionary from 'style-dictionary';
import { composeTokenObjectFormat } from './formats/compose-token-object.mjs';
import {
  androidColorsFormat,
  androidDimensionsFormat,
  androidTextAppearancesFormat,
  androidTextAppearancesWithLetterSpacingFormat,
} from './formats/android-resources.mjs';
import { scssCustomPropertiesFormat } from './formats/scss-custom-properties.mjs';
import { scssFontFacesFormat } from './formats/scss-font-faces.mjs';
import { resolveOutputTargets, tokensSourcePath } from './output-targets.mjs';

const formats = [
  scssCustomPropertiesFormat,
  scssFontFacesFormat,
  composeTokenObjectFormat,
  androidColorsFormat,
  androidDimensionsFormat,
  androidTextAppearancesFormat,
  androidTextAppearancesWithLetterSpacingFormat,
];

const PATH_NAME_TRANSFORM = 'wdt/name/path';

function registerExtensions() {
  for (const format of formats) {
    StyleDictionary.registerFormat(format);
  }
  StyleDictionary.registerTransform({
    name: PATH_NAME_TRANSFORM,
    type: 'name',
    transform: (token) => token.path.join('.'),
  });
}

function toPlatform(target) {
  return {
    transforms: [PATH_NAME_TRANSFORM],
    buildPath: target.buildPath,
    files: target.files,
  };
}

export async function generateDesignTokens(rootDirectory) {
  registerExtensions();
  const targets = resolveOutputTargets(rootDirectory);
  const styleDictionary = new StyleDictionary({
    source: [tokensSourcePath],
    log: { verbosity: 'silent', warnings: 'error' },
    platforms: Object.fromEntries(targets.map((target) => [target.name, toPlatform(target)])),
  });
  await styleDictionary.buildAllPlatforms();
}
