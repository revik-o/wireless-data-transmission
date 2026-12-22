import { REQUIRED_ROOT_ATTRIBUTES } from './icon-geometry.mjs';

const ALLOWED_PATH_ATTRIBUTES = ['d'];
const PATH_DATA_CHARACTERS = /^[MmLlHhVvCcSsQqTtAaZz0-9.,\s-]+$/;
const FILE_NAME_WORDS = /^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$/;
const ELEMENT_PATTERN = /<(\/?)([A-Za-z][\w:-]*)([^<>]*?)(\/?)>/g;
const ATTRIBUTE_PATTERN = /^\s+([\w:-]+)="([^"]*)"/;

function fail(fileName, reason) {
  throw new Error(`${fileName}.svg: ${reason}`);
}

function parseAttributes(fileName, elementName, attributeText) {
  const attributes = [];
  let rest = attributeText;
  for (
    let match = ATTRIBUTE_PATTERN.exec(rest);
    match !== null;
    match = ATTRIBUTE_PATTERN.exec(rest)
  ) {
    if (attributes.some(([name]) => name === match[1])) {
      fail(fileName, `the ${elementName} element repeats the attribute ${match[1]}`);
    }
    attributes.push([match[1], match[2]]);
    rest = rest.slice(match[0].length);
  }
  if (rest.trim() !== '') {
    fail(
      fileName,
      `the ${elementName} element has attribute text that is not name="value": ${rest.trim()}`,
    );
  }
  return attributes;
}

function checkOnlyWhitespaceBetweenElements(fileName, content) {
  const textOutsideElements = content.replace(ELEMENT_PATTERN, '');
  if (textOutsideElements.trim() !== '') {
    fail(fileName, `text outside the elements is not allowed: ${textOutsideElements.trim()}`);
  }
}

function checkRootAttributes(fileName, attributes) {
  const attributeMap = new Map(attributes);
  for (const [name, expected] of Object.entries(REQUIRED_ROOT_ATTRIBUTES)) {
    if (attributeMap.get(name) !== expected) {
      fail(
        fileName,
        `expected ${name}="${expected}" but found ${attributeMap.get(name) ?? 'none'}`,
      );
    }
  }
  const unknown = attributes.find(([name]) => !(name in REQUIRED_ROOT_ATTRIBUTES));
  if (unknown !== undefined) {
    fail(fileName, `the svg element has the attribute ${unknown[0]}, which is not allowed`);
  }
}

function readPathData(fileName, attributes) {
  const unknown = attributes.find(([name]) => !ALLOWED_PATH_ATTRIBUTES.includes(name));
  if (unknown !== undefined) {
    fail(fileName, `the path element has the attribute ${unknown[0]}, which is not allowed`);
  }
  const pathData = attributes.find(([name]) => name === 'd')?.[1];
  if (pathData === undefined || pathData.trim() === '' || !PATH_DATA_CHARACTERS.test(pathData)) {
    fail(fileName, 'the path element needs a d attribute with plain path commands and numbers');
  }
  return pathData.trim();
}

export function parseIconSvg(fileName, content) {
  if (!FILE_NAME_WORDS.test(fileName)) {
    fail(fileName, 'the file name must be lowercase words joined by hyphens');
  }
  if (content.includes('<!--')) {
    fail(fileName, 'comments are not allowed');
  }
  checkOnlyWhitespaceBetweenElements(fileName, content);
  const elements = [...content.matchAll(ELEMENT_PATTERN)].map((match) => ({
    isClosing: match[1] === '/',
    name: match[2],
    attributes: parseAttributes(fileName, match[2], match[3]),
    isSelfClosing: match[4] === '/',
  }));
  const names = elements.map((element) => `${element.isClosing ? '/' : ''}${element.name}`);
  const isSinglePath =
    names.length === 3 && names[0] === 'svg' && names[1] === 'path' && names[2] === '/svg';
  if (!isSinglePath || !elements[1].isSelfClosing) {
    fail(
      fileName,
      `only one svg element holding one path element is allowed, found ${names.join(' ')}`,
    );
  }
  checkRootAttributes(fileName, elements[0].attributes);
  return { fileName, pathData: readPathData(fileName, elements[1].attributes) };
}
