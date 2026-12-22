import { formatKotlinColor } from '../color.mjs';
import { DESIGN_SYSTEM_PACKAGE } from '../design-system-package.mjs';
import { findFontFamily } from '../font-catalog.mjs';
import { formatKotlinFloat, formatKotlinScaledNumber } from '../measure.mjs';
import { buildTokenModel, findScope, listMemberWords } from '../token-model.mjs';
import { toCamelCase, toSnakeCase } from '../words.mjs';

const OBJECT_NAME = 'WdtDesignTokens';
const INDENT = '    ';
const CONSTANT_KINDS = new Set(['duration', 'number']);

const IMPORTS = [
  'androidx.compose.animation.core.CubicBezierEasing',
  'androidx.compose.ui.graphics.Color',
  'androidx.compose.ui.text.TextStyle',
  'androidx.compose.ui.text.font.Font',
  'androidx.compose.ui.text.font.FontFamily',
  'androidx.compose.ui.text.font.FontWeight',
  'androidx.compose.ui.unit.dp',
  'androidx.compose.ui.unit.sp',
  'com.revik.wdt.designresources.R',
];
const SCOPED_GROUP_NAMES = { motion: 'Motion', icon: 'Icons' };

const GROUP_NAMES_BY_KIND = {
  color: 'Colors',
  dimension: 'Dimensions',
  fontFamily: 'FontFamilies',
  typography: 'TextStyles',
};

function placeToken(token) {
  const scope = findScope(token);
  const group = scope === null ? GROUP_NAMES_BY_KIND[token.kind] : SCOPED_GROUP_NAMES[scope];
  return group === undefined ? null : { group, memberWords: listMemberWords(token) };
}

function renderFontFamily(token) {
  const fonts = findFontFamily(token.families[0]).faces.map(
    (face) => `${INDENT}Font(R.font.${face.androidResource}, FontWeight.W${face.weight}),`,
  );
  return ['FontFamily(', ...fonts, ')'];
}

function renderTextStyle(token, familyMembers) {
  const { style } = token;
  const familyMember = familyMembers.get(style.primaryFamily);
  return [
    'TextStyle(',
    `${INDENT}fontFamily = FontFamilies.${familyMember},`,
    `${INDENT}fontWeight = FontWeight.W${style.weight},`,
    `${INDENT}fontSize = ${formatKotlinScaledNumber(style.fontSize, 'sp')},`,
    `${INDENT}lineHeight = ${formatKotlinScaledNumber(style.lineHeight, 'sp')},`,
    `${INDENT}letterSpacing = ${formatKotlinScaledNumber(style.letterSpacing, 'sp')},`,
    ')',
  ];
}

function renderValue(token, familyMembers) {
  switch (token.kind) {
    case 'color':
      return [formatKotlinColor(token.color)];
    case 'dimension':
      return [formatKotlinScaledNumber(token.pixels, 'dp')];
    case 'fontFamily':
      return renderFontFamily(token);
    case 'typography':
      return renderTextStyle(token, familyMembers);
    case 'duration':
      return [String(token.milliseconds)];
    case 'cubicBezier':
      return [`CubicBezierEasing(${token.points.map(formatKotlinFloat).join(', ')})`];
    case 'number':
      return [
        Number.isInteger(token.number) ? String(token.number) : formatKotlinFloat(token.number),
      ];
    default:
      return null;
  }
}

function buildFamilyMembers(model) {
  return new Map(
    model
      .filter((token) => token.kind === 'fontFamily')
      .map((token) => [token.families[0], toCamelCase(listMemberWords(token))]),
  );
}

function collectGroups(model) {
  const familyMembers = buildFamilyMembers(model);
  const groups = new Map();
  for (const token of model) {
    const placement = placeToken(token);
    const value = renderValue(token, familyMembers);
    if (placement === null || value === null) {
      continue;
    }
    const members = groups.get(placement.group) ?? [];
    members.push(describeMember(token, placement.memberWords, value));
    groups.set(placement.group, members);
  }
  return groups;
}

function describeMember(token, memberWords, value) {
  if (CONSTANT_KINDS.has(token.kind)) {
    return { declaration: 'const val', name: toSnakeCase(memberWords).toUpperCase(), value };
  }
  return { declaration: 'val', name: toCamelCase(memberWords), value };
}

function renderMember(member) {
  const memberIndent = INDENT.repeat(2);
  const declaration = `${memberIndent}${member.declaration} ${member.name} =`;
  if (member.value.length === 1) {
    return [`${declaration} ${member.value[0]}`];
  }
  const valueIndent = INDENT.repeat(3);
  return [declaration, ...member.value.map((line) => `${valueIndent}${line}`)];
}

function renderGroup(groupName, members) {
  return [`${INDENT}object ${groupName} {`, ...members.flatMap(renderMember), `${INDENT}}`];
}

export function renderComposeTokenObject(tokens) {
  const groups = collectGroups(buildTokenModel(tokens));
  const renderedGroups = [...groups.entries()].map(([groupName, members]) =>
    renderGroup(groupName, members),
  );
  const body = renderedGroups.flatMap((lines, index) => (index === 0 ? lines : ['', ...lines]));
  return [
    `package ${DESIGN_SYSTEM_PACKAGE}`,
    '',
    ...IMPORTS.map((importName) => `import ${importName}`),
    '',
    `object ${OBJECT_NAME} {`,
    ...body,
    '}',
    '',
  ].join('\n');
}

export const composeTokenObjectFormat = {
  name: 'wdt/compose/token-object',
  format: ({ dictionary }) => renderComposeTokenObject(dictionary.allTokens),
};
