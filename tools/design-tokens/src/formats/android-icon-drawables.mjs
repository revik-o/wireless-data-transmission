import {
  ICON_SIZE,
  ICON_STROKE_LINE_CAP,
  ICON_STROKE_LINE_JOIN,
  ICON_STROKE_WIDTH,
} from '../icons/icon-geometry.mjs';
import { expandIconWords } from '../icons/expand-icon-words.mjs';
import { toSnakeCase } from '../words.mjs';
import { buildKeepAttribute } from './android-resources.mjs';

const XML_DECLARATION = '<?xml version="1.0" encoding="utf-8"?>';
const DRAWABLE_PREFIX = 'icon_';
const STROKE_COLOR = '#FFFFFFFF';

export function toDrawableName(icon) {
  return `${DRAWABLE_PREFIX}${toSnakeCase(expandIconWords(icon.words))}`;
}

export function renderVectorDrawable(icon) {
  return [
    XML_DECLARATION,
    '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
    `    android:width="${ICON_SIZE}dp"`,
    `    android:height="${ICON_SIZE}dp"`,
    `    android:viewportWidth="${ICON_SIZE}"`,
    `    android:viewportHeight="${ICON_SIZE}">`,
    '    <path',
    `        android:pathData="${icon.pathData}"`,
    `        android:strokeColor="${STROKE_COLOR}"`,
    `        android:strokeWidth="${ICON_STROKE_WIDTH}"`,
    `        android:strokeLineCap="${ICON_STROKE_LINE_CAP}"`,
    `        android:strokeLineJoin="${ICON_STROKE_LINE_JOIN}" />`,
    '</vector>',
    '',
  ].join('\n');
}

export function renderIconKeepRules(icons) {
  const resources = icons.map((icon) => ({ type: 'drawable', name: toDrawableName(icon) }));
  const keepAttribute = buildKeepAttribute(resources, [DRAWABLE_PREFIX]);
  return [
    XML_DECLARATION,
    `<resources xmlns:tools="http://schemas.android.com/tools" ${keepAttribute} />`,
    '',
  ].join('\n');
}
