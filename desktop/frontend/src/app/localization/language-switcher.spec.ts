import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { LanguageSwitcher } from './language-switcher';
import { PageReloader } from './page-reloader';

describe('LanguageSwitcher', () => {
  let reloadCount: number;

  function configure(localeIdentifier: string): LanguageSwitcher {
    reloadCount = 0;
    TestBed.configureTestingModule({
      providers: [
        { provide: LOCALE_ID, useValue: localeIdentifier },
        {
          provide: PageReloader,
          useValue: { reloadWithoutLanguageParameter: () => (reloadCount += 1) },
        },
      ],
    });
    return TestBed.inject(LanguageSwitcher);
  }

  afterEach(() => {
    window.localStorage.clear();
  });

  test('reports the language of the current locale', () => {
    expect(configure('ru').currentLanguage).toBe('ru');
  });

  test('reports English for a locale the application does not translate', () => {
    expect(configure('de').currentLanguage).toBe('en');
  });

  test('switching stores the language and reloads the page once', () => {
    const languageSwitcher = configure('en');

    languageSwitcher.switchTo('uk');

    expect(window.localStorage.getItem('wdt.language')).toBe('uk');
    expect(reloadCount).toBe(1);
  });
});
