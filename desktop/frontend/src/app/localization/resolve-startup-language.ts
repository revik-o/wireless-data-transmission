import { LanguageEnvironment } from './language-environment';
import { SupportedLanguage, isSupportedLanguage } from './supported-language';

function languageSubtag(languageTag: string): string {
  return languageTag.split('-')[0]?.toLowerCase() ?? '';
}

export function resolveStartupLanguage(
  languageEnvironment: LanguageEnvironment,
): SupportedLanguage {
  const { requestedLanguageParameter, browserLanguages } = languageEnvironment;
  if (isSupportedLanguage(requestedLanguageParameter)) {
    return requestedLanguageParameter;
  }
  const browserLanguage = browserLanguages.map(languageSubtag).find(isSupportedLanguage);
  return browserLanguage ?? 'en';
}
