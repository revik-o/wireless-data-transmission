import { DESIGN_SYSTEM_PACKAGE } from '../design-system-package.mjs';
import { expandIconWords } from '../icons/expand-icon-words.mjs';
import { toCamelCase } from '../words.mjs';
import { toDrawableName } from './android-icon-drawables.mjs';

const HARD_KEYWORDS = new Set([
  'as',
  'break',
  'class',
  'continue',
  'do',
  'else',
  'false',
  'for',
  'fun',
  'if',
  'in',
  'interface',
  'is',
  'null',
  'object',
  'package',
  'return',
  'super',
  'this',
  'throw',
  'true',
  'try',
  'typealias',
  'typeof',
  'val',
  'var',
  'when',
  'while',
]);

export const ICON_ACCESSOR_PACKAGE = DESIGN_SYSTEM_PACKAGE;
export const ICON_ACCESSOR_OBJECT = 'WdtIcons';

function toMemberName(icon) {
  const name = toCamelCase(expandIconWords(icon.words));
  return HARD_KEYWORDS.has(name) ? `\`${name}\`` : name;
}

export function renderIconAccessor(icons) {
  const members = icons.map((icon) =>
    [
      '    @get:DrawableRes',
      `    val ${toMemberName(icon)}: Int = R.drawable.${toDrawableName(icon)}`,
    ].join('\n'),
  );
  return [
    `package ${ICON_ACCESSOR_PACKAGE}`,
    '',
    'import androidx.annotation.DrawableRes',
    'import com.revik.wdt.designresources.R',
    '',
    `object ${ICON_ACCESSOR_OBJECT} {`,
    members.join('\n\n'),
    '}',
    '',
  ].join('\n');
}
