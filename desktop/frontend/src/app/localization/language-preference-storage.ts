import { SupportedLanguage, isSupportedLanguage } from './supported-language';

const languageStorageKey = 'wdt.language';

export function readStoredLanguage(storage: Pick<Storage, 'getItem'>): SupportedLanguage | null {
  const storedLanguage = storage.getItem(languageStorageKey);
  return isSupportedLanguage(storedLanguage) ? storedLanguage : null;
}

export function storeLanguage(
  storage: Pick<Storage, 'setItem'>,
  language: SupportedLanguage,
): void {
  storage.setItem(languageStorageKey, language);
}
