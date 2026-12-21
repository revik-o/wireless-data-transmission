function token(path, type, value) {
  return { path, $type: type, $value: value };
}

export const fixtureTokens = [
  token(['primitive', 'color', 'gray', '0'], 'color', '#ffffff'),
  token(['theme', 'light', 'background', 'canvas'], 'color', '#f5f5f7'),
  token(['theme', 'dark', 'background', 'canvas'], 'color', '#0d0d0f'),
  token(['theme', 'dark', 'background', 'scrim'], 'color', '#000000a8'),
  token(['theme', 'dark', 'status', 'informationSoft'], 'color', '#12213a'),
  token(['dimension', 'space', '8'], 'dimension', '8px'),
  token(['dimension', 'radius', 'extraSmall'], 'dimension', '4px'),
  token(['font', 'family', 'sans'], 'fontFamily', ['Inter', 'Roboto', 'sans-serif']),
  token(['font', 'family', 'monospace'], 'fontFamily', ['JetBrains Mono', 'monospace']),
  token(['typography', 'title', 'large'], 'typography', {
    fontFamily: ['Inter', 'Roboto', 'sans-serif'],
    fontWeight: 600,
    fontSize: '20px',
    lineHeight: '28px',
    letterSpacing: '-0.2px',
  }),
  token(['typography', 'mono', 'small'], 'typography', {
    fontFamily: ['JetBrains Mono', 'monospace'],
    fontWeight: 500,
    fontSize: '11px',
    lineHeight: '14px',
    letterSpacing: '0px',
  }),
  token(['shadow', 'popover'], 'shadow', [
    { color: '#00000059', offsetX: '0px', offsetY: '8px', blur: '24px', spread: '-4px' },
    { color: '#00000040', offsetX: '0px', offsetY: '1px', blur: '3px', spread: '0px' },
  ]),
  token(['motion', 'duration', 'fast'], 'duration', '120ms'),
  token(['motion', 'easing', 'decelerate'], 'cubicBezier', [0, 0, 0.2, 1]),
  token(['motion', 'pageTransitionOffset'], 'dimension', '24px'),
  token(['motion', 'progressUpdatesPerSecond'], 'number', 4),
  token(['motion', 'offlineDeviceOpacity'], 'number', 0.55),
  token(['icon', 'size'], 'dimension', '24px'),
  token(['icon', 'strokeWidth'], 'number', 1.75),
];
