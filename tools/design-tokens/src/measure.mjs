const MEASURE = /^(-?[0-9]+(?:\.[0-9]+)?)(px|ms)$/;

export function parseMeasure(text, expectedUnit) {
  const match = MEASURE.exec(text);
  if (match === null || match[2] !== expectedUnit) {
    throw new Error(`Expected a value in ${expectedUnit}: ${text}`);
  }
  return Number.parseFloat(match[1]);
}

export function formatPlainNumber(value) {
  return String(value);
}

export function formatKotlinFloat(value) {
  return `${value}f`;
}

export function formatKotlinScaledNumber(value, suffix) {
  const literal = value < 0 ? `(${value})` : String(value);
  return `${literal}.${suffix}`;
}
