import { readStoredLanguage, storeLanguage } from './language-preference-storage';

function createStorage(initialValue: string | null): Storage {
  const backing = new Map<string, string>();
  if (initialValue !== null) {
    backing.set('wdt.language', initialValue);
  }
  return {
    getItem: (key: string) => backing.get(key) ?? null,
    setItem: (key: string, value: string) => void backing.set(key, value),
  } as Storage;
}

describe('language preference storage', () => {
  test('reads back a stored supported language', () => {
    const storage = createStorage(null);

    storeLanguage(storage, 'uk');

    expect(readStoredLanguage(storage)).toBe('uk');
  });

  test('treats an unsupported stored value as no preference', () => {
    expect(readStoredLanguage(createStorage('klingon'))).toBeNull();
  });

  test('treats a missing value as no preference', () => {
    expect(readStoredLanguage(createStorage(null))).toBeNull();
  });
});
