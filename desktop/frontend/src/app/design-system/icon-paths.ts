export const iconPaths = {
  minimize: 'M5 13H19',
  maximize:
    'M7 6.5H17C17.828 6.5 18.5 7.17 18.5 8V18C18.5 18.83 17.828 19.5 17 19.5H7C6.172 19.5 5.5 18.83 5.5 18V8C5.5 7.17 6.172 6.5 7 6.5Z',
  close: 'M6 7L12 13M12 13L18 19M12 13L18 7M12 13L6 19',
} as const;

export type IconName = keyof typeof iconPaths;
