import { Plural, getLocalePluralCase } from '@angular/common';
import { clearTranslations } from '@angular/localize';
import { loadTranslationsFor } from './load-translations-for';

function translatedLanguageLabel(): string {
  return $localize`:@@languagePickerLabel:Language`;
}

describe('loadTranslationsFor', () => {
  afterEach(() => {
    clearTranslations();
  });

  test('keeps the English source text for en', async () => {
    await loadTranslationsFor('en');

    expect(translatedLanguageLabel()).toBe('Language');
  });

  test('translates messages to Russian for ru', async () => {
    await loadTranslationsFor('ru');

    expect(translatedLanguageLabel()).toBe('Язык');
  });

  test('translates messages to Ukrainian for uk', async () => {
    await loadTranslationsFor('uk');

    expect(translatedLanguageLabel()).toBe('Мова');
  });

  test('registers the Russian plural rules with one, few and many forms', async () => {
    await loadTranslationsFor('ru');

    const pluralCase = getLocalePluralCase('ru');

    expect([pluralCase(21), pluralCase(22), pluralCase(25)]).toEqual([
      Plural.One,
      Plural.Few,
      Plural.Many,
    ]);
  });

  test('registers the Ukrainian plural rules with one, few and many forms', async () => {
    await loadTranslationsFor('uk');

    const pluralCase = getLocalePluralCase('uk');

    expect([pluralCase(21), pluralCase(22), pluralCase(25)]).toEqual([
      Plural.One,
      Plural.Few,
      Plural.Many,
    ]);
  });
});
