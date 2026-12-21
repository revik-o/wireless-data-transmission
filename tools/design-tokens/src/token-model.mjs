import { parseColor } from './color.mjs';
import { parseMeasure } from './measure.mjs';
import { splitPathIntoWords } from './words.mjs';

const THEME_PATH_SEGMENT_COUNT = 2;
const DIMENSION_ROOT_SEGMENT_COUNT = 1;
const LEADING_WORD_COUNT_BY_KIND = { color: 1, fontFamily: 2, typography: 1 };
const SCOPE_WORDS = new Set(['motion', 'icon']);

export function isGeneratedToken(token) {
  const [rootSegment, themeSegment] = token.path;
  if (rootSegment === 'primitive') {
    return false;
  }
  return rootSegment !== 'theme' || themeSegment === 'dark';
}

function toShadowLayer(layer) {
  return {
    color: parseColor(layer.color),
    offsetX: parseMeasure(layer.offsetX, 'px'),
    offsetY: parseMeasure(layer.offsetY, 'px'),
    blur: parseMeasure(layer.blur, 'px'),
    spread: parseMeasure(layer.spread, 'px'),
  };
}

function toTypographyStyle(value) {
  return {
    families: value.fontFamily,
    primaryFamily: value.fontFamily[0],
    weight: value.fontWeight,
    fontSize: parseMeasure(value.fontSize, 'px'),
    lineHeight: parseMeasure(value.lineHeight, 'px'),
    letterSpacing: parseMeasure(value.letterSpacing, 'px'),
  };
}

function describeToken(token) {
  const pathWords = splitPathIntoWords(token.path);
  switch (token.$type) {
    case 'color':
      return {
        kind: 'color',
        words: ['color', ...pathWords.slice(THEME_PATH_SEGMENT_COUNT)],
        color: parseColor(token.$value),
      };
    case 'dimension':
      return {
        kind: 'dimension',
        words:
          pathWords[0] === 'dimension' ? pathWords.slice(DIMENSION_ROOT_SEGMENT_COUNT) : pathWords,
        pixels: parseMeasure(token.$value, 'px'),
      };
    case 'fontFamily':
      return { kind: 'fontFamily', words: pathWords, families: token.$value };
    case 'typography':
      return { kind: 'typography', words: pathWords, style: toTypographyStyle(token.$value) };
    case 'shadow':
      return { kind: 'shadow', words: pathWords, layers: token.$value.map(toShadowLayer) };
    case 'duration':
      return { kind: 'duration', words: pathWords, milliseconds: parseMeasure(token.$value, 'ms') };
    case 'cubicBezier':
      return { kind: 'cubicBezier', words: pathWords, points: token.$value };
    case 'number':
      return { kind: 'number', words: pathWords, number: token.$value };
    default:
      throw new Error(`Unsupported token type ${token.$type} at ${token.path.join('.')}`);
  }
}

export function buildTokenModel(tokens) {
  return tokens.filter(isGeneratedToken).map(describeToken);
}

export function selectTokens(model, kind) {
  return model.filter((token) => token.kind === kind);
}

export function findScope(token) {
  return SCOPE_WORDS.has(token.words[0]) ? token.words[0] : null;
}

export function listMemberWords(token) {
  if (findScope(token) !== null) {
    return token.words.slice(1);
  }
  return token.words.slice(LEADING_WORD_COUNT_BY_KIND[token.kind] ?? 0);
}
