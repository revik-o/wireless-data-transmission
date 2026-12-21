import { formatWebColor } from '../color.mjs';
import { buildTokenModel } from '../token-model.mjs';
import { toKebabCase } from '../words.mjs';

const CUBIC_BEZIER_TEMPLATE = (points) => `cubic-bezier(${points.join(', ')})`;

function quoteFamily(family) {
  return family.includes(' ') ? `'${family}'` : family;
}

function formatShadowLayer(layer) {
  const lengths = [layer.offsetX, layer.offsetY, layer.blur, layer.spread].map(
    (length) => `${length}px`,
  );
  return `${lengths.join(' ')} ${formatWebColor(layer.color)}`;
}

function describeTypography(token) {
  const { style } = token;
  const base = toKebabCase(token.words);
  return [
    [`${base}-font-family`, style.families.map(quoteFamily).join(', ')],
    [`${base}-font-weight`, String(style.weight)],
    [`${base}-font-size`, `${style.fontSize}px`],
    [`${base}-line-height`, `${style.lineHeight}px`],
    [`${base}-letter-spacing`, `${style.letterSpacing}px`],
  ];
}

function describeToken(token) {
  const name = toKebabCase(token.words);
  switch (token.kind) {
    case 'color':
      return [[name, formatWebColor(token.color)]];
    case 'dimension':
      return [[name, `${token.pixels}px`]];
    case 'fontFamily':
      return [[name, token.families.map(quoteFamily).join(', ')]];
    case 'typography':
      return describeTypography(token);
    case 'shadow':
      return [[name, token.layers.map(formatShadowLayer).join(', ')]];
    case 'duration':
      return [[name, `${token.milliseconds}ms`]];
    case 'cubicBezier':
      return [[name, CUBIC_BEZIER_TEMPLATE(token.points)]];
    default:
      return [[name, String(token.number)]];
  }
}

export function renderScssCustomProperties(tokens) {
  const declarations = buildTokenModel(tokens)
    .flatMap(describeToken)
    .map(([name, value]) => `  --${name}: ${value};`);
  return [':root {', ...declarations, '}', ''].join('\n');
}

export const scssCustomPropertiesFormat = {
  name: 'wdt/scss/custom-properties',
  format: ({ dictionary }) => renderScssCustomProperties(dictionary.allTokens),
};
