import { LanguageEnvironment } from './language-environment';
import { SupportedLanguage, isSupportedLanguage } from './supported-language';

function languageSubtag(languageTag: string): string {
  return languageTag.split('-')[0]?.toLowerCase() ?? '';
}

export function resolveStartupLanguage(
  languageEnvironment: LanguageEnvironment,
): SupportedLanguage {
  const { requestedLanguageParameter, storedLanguage, browserLanguages } = languageEnvironment;
  if (isSupportedLanguage(requestedLanguageParameter)) {
    return requestedLanguageParameter;
  }
  if (storedLanguage !== null) {
    return storedLanguage;
  }
  const browserLanguage = browserLanguages.map(languageSubtag).find(isSupportedLanguage);
  return browserLanguage ?? 'en';
}
