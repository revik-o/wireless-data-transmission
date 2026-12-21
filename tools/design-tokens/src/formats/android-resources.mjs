import { formatAndroidColor } from '../color.mjs';
import { findFontFace } from '../font-catalog.mjs';
import { buildTokenModel, listMemberWords, selectTokens } from '../token-model.mjs';
import { toPascalCase, toSnakeCase } from '../words.mjs';

const XML_DECLARATION = '<?xml version="1.0" encoding="utf-8"?>';
const TEXT_APPEARANCE_PREFIX = 'TextAppearance.Wdt.';
const COLOR_GROUP_PREFIXES = ['color_'];
const DIMENSION_GROUP_PREFIXES = [
  'space_',
  'radius_',
  'screen_padding_',
  'typography_',
  'motion_',
  'icon_',
];
const STYLE_GROUP_PREFIXES = [TEXT_APPEARANCE_PREFIX];

function resource(type, name, lines) {
  return { type, name, lines };
}

export function buildKeepAttribute(resources, groupPrefixes) {
  const patterns = resources.map((entry) => {
    const prefix = groupPrefixes.find((candidate) => entry.name.startsWith(candidate));
    if (prefix === undefined) {
      throw new Error(`The resource ${entry.name} has no declared group prefix`);
    }
    return `@${entry.type}/${prefix}*`;
  });
  return `tools:keep="${[...new Set(patterns)].join(',')}"`;
}

function renderResources(resources, groupPrefixes) {
  const opening = `<resources xmlns:tools="http://schemas.android.com/tools" ${buildKeepAttribute(resources, groupPrefixes)}>`;
  const lines = resources.flatMap((entry) => entry.lines.map((line) => `    ${line}`));
  return [XML_DECLARATION, opening, ...lines, '</resources>', ''].join('\n');
}

export function renderAndroidColors(tokens) {
  const resources = selectTokens(buildTokenModel(tokens), 'color').map((token) => {
    const name = toSnakeCase(token.words);
    return resource('color', name, [
      `<color name="${name}">${formatAndroidColor(token.color)}</color>`,
    ]);
  });
  return renderResources(resources, COLOR_GROUP_PREFIXES);
}

function describeTypographyDimensions(token) {
  const base = toSnakeCase(token.words);
  return [
    resource('dimen', `${base}_font_size`, [
      `<dimen name="${base}_font_size">${token.style.fontSize}sp</dimen>`,
    ]),
    resource('dimen', `${base}_line_height`, [
      `<dimen name="${base}_line_height">${token.style.lineHeight}sp</dimen>`,
    ]),
  ];
}

function describeNumber(name, number) {
  if (Number.isInteger(number)) {
    return resource('integer', name, [`<integer name="${name}">${number}</integer>`]);
  }
  return resource('dimen', name, [
    `<item name="${name}" type="dimen" format="float">${number}</item>`,
  ]);
}

function describeDimensionResources(token) {
  const name = toSnakeCase(token.words);
  switch (token.kind) {
    case 'dimension':
      return [resource('dimen', name, [`<dimen name="${name}">${token.pixels}dp</dimen>`])];
    case 'typography':
      return describeTypographyDimensions(token);
    case 'duration':
      return [describeNumber(name, token.milliseconds)];
    case 'number':
      return [describeNumber(name, token.number)];
    default:
      return [];
  }
}

export function renderAndroidDimensions(tokens) {
  const resources = buildTokenModel(tokens).flatMap(describeDimensionResources);
  return renderResources(resources, DIMENSION_GROUP_PREFIXES);
}

function describeTextAppearance(token, includeLetterSpacing) {
  const base = toSnakeCase(token.words);
  const styleName = `${TEXT_APPEARANCE_PREFIX}${toPascalCase(listMemberWords(token))}`;
  const face = findFontFace(token.style.primaryFamily, token.style.weight);
  const items = [
    `<item name="android:textSize">@dimen/${base}_font_size</item>`,
    `<item name="fontFamily">@font/${face.androidResource}</item>`,
  ];
  if (includeLetterSpacing) {
    const letterSpacingEm = Number((token.style.letterSpacing / token.style.fontSize).toFixed(4));
    items.push(`<item name="android:letterSpacing">${letterSpacingEm}</item>`);
  }
  return resource('style', styleName, [
    `<style name="${styleName}" parent="">`,
    ...items.map((item) => `    ${item}`),
    '</style>',
  ]);
}

export function renderAndroidTextAppearances(tokens, includeLetterSpacing) {
  const resources = selectTokens(buildTokenModel(tokens), 'typography').map((token) =>
    describeTextAppearance(token, includeLetterSpacing),
  );
  return renderResources(resources, STYLE_GROUP_PREFIXES);
}

export const androidColorsFormat = {
  name: 'wdt/android/colors',
  format: ({ dictionary }) => renderAndroidColors(dictionary.allTokens),
};

export const androidDimensionsFormat = {
  name: 'wdt/android/dimensions',
  format: ({ dictionary }) => renderAndroidDimensions(dictionary.allTokens),
};

export const androidTextAppearancesFormat = {
  name: 'wdt/android/text-appearances',
  format: ({ dictionary }) => renderAndroidTextAppearances(dictionary.allTokens, false),
};

export const androidTextAppearancesWithLetterSpacingFormat = {
  name: 'wdt/android/text-appearances-with-letter-spacing',
  format: ({ dictionary }) => renderAndroidTextAppearances(dictionary.allTokens, true),
};
