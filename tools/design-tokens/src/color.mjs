const HEXADECIMAL_COLOR = /^#([0-9a-f]{6})([0-9a-f]{2})?$/i;
const OPAQUE_ALPHA = 255;

export function parseColor(text) {
  const match = HEXADECIMAL_COLOR.exec(text);
  if (match === null) {
    throw new Error(`Unsupported color value: ${text}`);
  }
  const rgb = match[1].toLowerCase();
  const alpha = match[2] === undefined ? OPAQUE_ALPHA : Number.parseInt(match[2], 16);
  return {
    red: Number.parseInt(rgb.slice(0, 2), 16),
    green: Number.parseInt(rgb.slice(2, 4), 16),
    blue: Number.parseInt(rgb.slice(4, 6), 16),
    alpha,
  };
}

const RGB_CHANNELS = ['red', 'green', 'blue'];
const ARGB_CHANNELS = ['alpha', ...RGB_CHANNELS];

function toHexadecimalPair(channel) {
  return channel.toString(16).padStart(2, '0');
}

function toHexadecimalBytes(color, channelNames) {
  return channelNames.map((channelName) => toHexadecimalPair(color[channelName])).join('');
}

function toOptionalAlphaBytes(color) {
  return color.alpha === OPAQUE_ALPHA ? '' : toHexadecimalPair(color.alpha);
}

export function formatWebColor(color) {
  return `#${toHexadecimalBytes(color, RGB_CHANNELS)}${toOptionalAlphaBytes(color)}`;
}

export function formatAndroidColor(color) {
  return `#${toOptionalAlphaBytes(color)}${toHexadecimalBytes(color, RGB_CHANNELS)}`;
}

export function formatKotlinColor(color) {
  return `Color(0x${toHexadecimalBytes(color, ARGB_CHANNELS).toUpperCase()})`;
}
