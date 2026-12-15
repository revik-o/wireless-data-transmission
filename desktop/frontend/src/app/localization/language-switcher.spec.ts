import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { LanguageSwitcher } from './language-switcher';
import { PageReloader } from './page-reloader';

describe('LanguageSwitcher', () => {
  const reloadedLanguages: string[] = [];

  function configure(localeIdentifier: string): LanguageSwitcher {
    reloadedLanguages.length = 0;
    TestBed.configureTestingModule({
      providers: [
        { provide: LOCALE_ID, useValue: localeIdentifier },
        {
          provide: PageReloader,
          useValue: { reloadWithLanguage: (language: string) => reloadedLanguages.push(language) },
        },
      ],
    });
    return TestBed.inject(LanguageSwitcher);
  }

  test('reports the language of the current locale', () => {
    expect(configure('ru').currentLanguage).toBe('ru');
  });

  test('reports English for a locale the application does not translate', () => {
    expect(configure('de').currentLanguage).toBe('en');
  });

  test('switching reloads the page once with the chosen language', () => {
    const languageSwitcher = configure('en');

    languageSwitcher.switchTo('uk');

    expect(reloadedLanguages).toEqual(['uk']);
  });
});
