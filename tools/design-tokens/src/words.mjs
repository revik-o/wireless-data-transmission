const WORD_BOUNDARY = /([a-z])([A-Z])|([a-zA-Z])([0-9])|([0-9])([a-zA-Z])/g;

export function splitIntoWords(segment) {
  return segment
    .replace(WORD_BOUNDARY, '$1$3$5 $2$4$6')
    .split(' ')
    .filter((word) => word.length > 0)
    .map((word) => word.toLowerCase());
}

export function splitPathIntoWords(path) {
  return path.flatMap((segment) => splitIntoWords(segment));
}

function capitalize(word) {
  return word.charAt(0).toUpperCase() + word.slice(1);
}

export function toKebabCase(words) {
  return words.join('-');
}

export function toSnakeCase(words) {
  return words.join('_');
}

export function toPascalCase(words) {
  return words.map((word) => capitalize(word)).join('');
}

export function toCamelCase(words) {
  const [firstWord, ...otherWords] = words;
  return firstWord + toPascalCase(otherWords);
}
