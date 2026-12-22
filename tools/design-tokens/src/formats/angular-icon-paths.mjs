const INDENT = '  ';

function renderEntry(icon) {
  return `${INDENT}'${icon.fileName}': '${icon.pathData}',`;
}

export function renderIconPaths(icons) {
  return [
    'export const iconPaths = {',
    ...icons.map(renderEntry),
    '} as const;',
    '',
    'export type IconName = keyof typeof iconPaths;',
    '',
  ].join('\n');
}
