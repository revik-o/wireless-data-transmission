import { findTranslationDifferences } from './find-translation-differences';
import { TranslationCatalog } from './translation-catalog';

const sourceCatalog: TranslationCatalog = {
  locale: 'en',
  translations: {
    title: 'Title',
    files: '{VAR_PLURAL, plural, one {{INTERPOLATION} file} other {{INTERPOLATION} files}}',
  },
};

describe('findTranslationDifferences', () => {
  test('reports nothing for a complete translation', () => {
    const translatedCatalog: TranslationCatalog = {
      locale: 'ru',
      translations: {
        title: 'Заголовок',
        files: '{VAR_PLURAL, plural, one {{INTERPOLATION} файл} other {{INTERPOLATION} файлов}}',
      },
    };

    expect(findTranslationDifferences(sourceCatalog, translatedCatalog)).toEqual([]);
  });

  test('reports a message identifier missing from the translation', () => {
    const translatedCatalog: TranslationCatalog = {
      locale: 'ru',
      translations: { files: sourceCatalog.translations['files'] ?? '' },
    };

    expect(findTranslationDifferences(sourceCatalog, translatedCatalog)).toEqual([
      'ru: missing message identifier title',
    ]);
  });

  test('reports a message identifier the source does not have', () => {
    const translatedCatalog: TranslationCatalog = {
      locale: 'uk',
      translations: { ...sourceCatalog.translations, leftover: 'Залишок' },
    };

    expect(findTranslationDifferences(sourceCatalog, translatedCatalog)).toEqual([
      'uk: unexpected message identifier leftover',
    ]);
  });

  test('reports a translation that lost an interpolation placeholder', () => {
    const translatedCatalog: TranslationCatalog = {
      locale: 'uk',
      translations: {
        title: 'Заголовок',
        files: '{VAR_PLURAL, plural, one {файл} other {файлів}}',
      },
    };

    expect(findTranslationDifferences(sourceCatalog, translatedCatalog)).toEqual([
      'uk: placeholders differ for files',
    ]);
  });
});
