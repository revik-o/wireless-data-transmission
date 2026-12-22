import { readdirSync, readFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { parseIconSvg } from './parse-icon-svg.mjs';

const SVG_EXTENSION = '.svg';

export function readIconSet(iconDirectory) {
  return readdirSync(iconDirectory)
    .filter((entryName) => entryName.endsWith(SVG_EXTENSION))
    .sort()
    .map((entryName) => {
      const fileName = basename(entryName, SVG_EXTENSION);
      const icon = parseIconSvg(fileName, readFileSync(join(iconDirectory, entryName), 'utf8'));
      return { ...icon, words: fileName.split('-') };
    });
}
