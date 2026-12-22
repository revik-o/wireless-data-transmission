import { repositoryRoot } from '../output-targets.mjs';
import {
  renderIconKeepRules,
  renderVectorDrawable,
  toDrawableName,
} from '../formats/android-icon-drawables.mjs';
import { renderIconPaths } from '../formats/angular-icon-paths.mjs';
import {
  ICON_ACCESSOR_OBJECT,
  ICON_ACCESSOR_PACKAGE,
  renderIconAccessor,
} from '../formats/kotlin-icon-accessor.mjs';
import { readIconSet } from './read-icon-set.mjs';

export const iconSourceDirectory = `${repositoryRoot}design/icons/`;
export const drawableDirectory = 'android/design-resources/src/main/res/drawable/';
export const DRAWABLE_FILE_PATTERN = /^icon_.*\.xml$/;

const iconKeepRulesPath = 'android/design-resources/src/main/res/values/design_resources_icons.xml';
const iconAccessorPath = `android/ui-modern/src/main/kotlin/${ICON_ACCESSOR_PACKAGE.replaceAll('.', '/')}/${ICON_ACCESSOR_OBJECT}.kt`;
const iconPathsPath = 'desktop/frontend/src/app/design-system/icon-paths.ts';

export function buildIconFiles(icons) {
  return [
    ...icons.map((icon) => ({
      path: `${drawableDirectory}${toDrawableName(icon)}.xml`,
      content: renderVectorDrawable(icon),
    })),
    { path: iconKeepRulesPath, content: renderIconKeepRules(icons) },
    { path: iconAccessorPath, content: renderIconAccessor(icons) },
    { path: iconPathsPath, content: renderIconPaths(icons) },
  ];
}

export function listIconOutputPaths(iconDirectory = iconSourceDirectory) {
  return buildIconFiles(readIconSet(iconDirectory)).map((file) => file.path);
}
