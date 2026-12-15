import { LanguageEnvironment } from './language-environment';
import { resolveStartupLanguage } from './resolve-startup-language';

const emptyEnvironment: LanguageEnvironment = {
  requestedLanguageParameter: null,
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

  test('prefers the requested language parameter over the browser language', () => {
    const language = resolveStartupLanguage({
      ...emptyEnvironment,
      requestedLanguageParameter: 'uk',
      browserLanguages: ['ru'],
    });

    expect(language).toBe('uk');
  });

  test('ignores an unsupported requested language parameter', () => {
    const language = resolveStartupLanguage({
      ...emptyEnvironment,
      requestedLanguageParameter: 'fr',
      browserLanguages: ['ru'],
    });

    expect(language).toBe('ru');
  });
});
