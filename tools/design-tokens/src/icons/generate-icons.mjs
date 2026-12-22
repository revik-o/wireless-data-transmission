import { mkdirSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import {
  buildIconFiles,
  DRAWABLE_FILE_PATTERN,
  drawableDirectory,
  iconSourceDirectory,
} from './icon-output-targets.mjs';
import { readIconSet } from './read-icon-set.mjs';

export function removeStaleDrawables(rootDirectory, files) {
  const generatedPaths = new Set(files.map((file) => `${rootDirectory}${file.path}`));
  const directory = `${rootDirectory}${drawableDirectory}`;
  for (const entryName of readdirSync(directory)) {
    if (DRAWABLE_FILE_PATTERN.test(entryName) && !generatedPaths.has(`${directory}${entryName}`)) {
      rmSync(`${directory}${entryName}`);
    }
  }
}

export function generateIcons(rootDirectory, iconDirectory = iconSourceDirectory) {
  const files = buildIconFiles(readIconSet(iconDirectory));
  for (const file of files) {
    mkdirSync(dirname(`${rootDirectory}${file.path}`), { recursive: true });
    writeFileSync(`${rootDirectory}${file.path}`, file.content);
  }
  removeStaleDrawables(rootDirectory, files);
}
