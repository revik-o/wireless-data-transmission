import { readFileSync } from 'node:fs';

const catalog = JSON.parse(readFileSync(new URL('./font-files.json', import.meta.url), 'utf8'));

export function listFontFamilies() {
  return catalog.families;
}

export function findFontFamily(family) {
  const familyEntry = catalog.families.find((entry) => entry.family === family);
  if (familyEntry === undefined) {
    throw new Error(`No bundled font files for the family ${family}`);
  }
  return familyEntry;
}

export function findFontFace(family, weight) {
  const familyEntry = catalog.families.find((entry) => entry.family === family);
  const face = familyEntry?.faces.find((candidate) => candidate.weight === weight);
  if (face === undefined) {
    throw new Error(`No bundled font file for ${family} at weight ${weight}`);
  }
  return face;
}
