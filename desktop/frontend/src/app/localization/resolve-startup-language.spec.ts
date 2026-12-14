import { LanguageEnvironment } from './language-environment';
import { resolveStartupLanguage } from './resolve-startup-language';

const emptyEnvironment: LanguageEnvironment = {
  requestedLanguageParameter: null,
  storedLanguage: null,
  browserLanguages: [],
};

describe('resolveStartupLanguage', () => {
  test('falls back to English without any signal', () => {
    expect(resolveStartupLanguage(emptyEnvironment)).toBe('en');
  });

  test('uses the first supported browser language and ignores the region', () => {
    const language = resolveStartupLanguage({
      ...emptyEnvironment,
      browserLanguages: ['de-DE', 'uk-UA', 'ru'],
    });

    expect(language).toBe('uk');
  });

  test('prefers the stored language over the browser language', () => {
    const language = resolveStartupLanguage({
      ...emptyEnvironment,
      storedLanguage: 'ru',
      browserLanguages: ['uk'],
    });

    expect(language).toBe('ru');
  });

  test('prefers the requested language parameter over the stored language', () => {
    const language = resolveStartupLanguage({
      ...emptyEnvironment,
      requestedLanguageParameter: 'uk',
      storedLanguage: 'ru',
    });

    expect(language).toBe('uk');
  });

  test('ignores an unsupported requested language parameter', () => {
    const language = resolveStartupLanguage({
      ...emptyEnvironment,
      requestedLanguageParameter: 'fr',
      storedLanguage: 'ru',
    });

    expect(language).toBe('ru');
  });
});
