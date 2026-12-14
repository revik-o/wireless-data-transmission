import { findTranslationDifferences } from '../testing/find-translation-differences';
import englishCatalog from './messages.en.json';
import russianCatalog from './messages.ru.json';
import ukrainianCatalog from './messages.uk.json';

describe('translation parity', () => {
  test('Russian has the same message identifiers and placeholders as English', () => {
    expect(findTranslationDifferences(englishCatalog, russianCatalog)).toEqual([]);
  });

  test('Ukrainian has the same message identifiers and placeholders as English', () => {
    expect(findTranslationDifferences(englishCatalog, ukrainianCatalog)).toEqual([]);
  });

  test('no message uses a generated numeric identifier', () => {
    const identifiers = [englishCatalog, russianCatalog, ukrainianCatalog].flatMap((catalog) =>
      Object.keys(catalog.translations),
    );

    expect(identifiers.filter((identifier) => /^\d+$/.test(identifier))).toEqual([]);
  });

  test('every translation file declares its own locale', () => {
    expect([russianCatalog.locale, ukrainianCatalog.locale]).toEqual(['ru', 'uk']);
  });
});
