import { listFontFamilies } from '../font-catalog.mjs';

const FONT_DIRECTORY = './fonts';

function renderFontFace(family, face) {
  return [
    '@font-face {',
    `  font-family: '${family}';`,
    `  src: url('${FONT_DIRECTORY}/${face.webFile}') format('woff2');`,
    `  font-weight: ${face.weight};`,
    '  font-style: normal;',
    '  font-display: swap;',
    '}',
  ].join('\n');
}

export function renderScssFontFaces() {
  const blocks = listFontFamilies().flatMap((entry) =>
    entry.faces.map((face) => renderFontFace(entry.family, face)),
  );
  return `${blocks.join('\n\n')}\n`;
}

export const scssFontFacesFormat = {
  name: 'wdt/scss/font-faces',
  format: () => renderScssFontFaces(),
};
