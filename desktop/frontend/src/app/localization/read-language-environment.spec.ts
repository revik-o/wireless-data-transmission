import { readLanguageEnvironment } from './read-language-environment';

describe('readLanguageEnvironment', () => {
  afterEach(() => {
    window.history.replaceState(null, '', '/');
  });

  test('reads the language query parameter and the browser languages', () => {
    window.history.replaceState(null, '', '/?language=ru');

    const languageEnvironment = readLanguageEnvironment(window);

    expect(languageEnvironment.requestedLanguageParameter).toBe('ru');
    expect(languageEnvironment.browserLanguages).toEqual(window.navigator.languages);
  });

  test('reports no parameter when the start address has none', () => {
    const languageEnvironment = readLanguageEnvironment(window);

    expect(languageEnvironment.requestedLanguageParameter).toBeNull();
  });

  test('does not read the language from browser storage', () => {
    window.localStorage.setItem('wdt.language', 'uk');

    const languageEnvironment = readLanguageEnvironment(window);

    expect(languageEnvironment).not.toHaveProperty('storedLanguage');
    expect(languageEnvironment.requestedLanguageParameter).toBeNull();
    window.localStorage.clear();
  });
});
