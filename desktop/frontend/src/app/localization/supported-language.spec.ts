import { isSupportedLanguage } from './supported-language';

describe('isSupportedLanguage', () => {
  test.each(['en', 'ru', 'uk'])('accepts %s', (language) => {
    expect(isSupportedLanguage(language)).toBe(true);
  });

  test.each(['de', 'EN', '', 'ru-RU'])('rejects %s', (language) => {
    expect(isSupportedLanguage(language)).toBe(false);
  });

  test('rejects values that are not strings', () => {
    expect(isSupportedLanguage(null)).toBe(false);
    expect(isSupportedLanguage(undefined)).toBe(false);
  });
});
