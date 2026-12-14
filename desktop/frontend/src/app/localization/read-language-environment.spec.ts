import { readLanguageEnvironment } from './read-language-environment';

describe('readLanguageEnvironment', () => {
  afterEach(() => {
    window.localStorage.clear();
    window.history.replaceState(null, '', '/');
  });

  test('reads the language query parameter, the stored language and the browser languages', () => {
    window.history.replaceState(null, '', '/?language=ru');
    window.localStorage.setItem('wdt.language', 'uk');

    const languageEnvironment = readLanguageEnvironment(window);

    expect(languageEnvironment.requestedLanguageParameter).toBe('ru');
    expect(languageEnvironment.storedLanguage).toBe('uk');
    expect(languageEnvironment.browserLanguages).toEqual(window.navigator.languages);
  });

  test('reports no parameter and no stored language when none exist', () => {
    const languageEnvironment = readLanguageEnvironment(window);

    expect(languageEnvironment.requestedLanguageParameter).toBeNull();
    expect(languageEnvironment.storedLanguage).toBeNull();
  });
});
