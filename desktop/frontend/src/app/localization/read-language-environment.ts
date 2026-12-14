import { languageQueryParameterName } from './language-query-parameter-name';
import { LanguageEnvironment } from './language-environment';
import { readStoredLanguage } from './language-preference-storage';

export function readLanguageEnvironment(browserWindow: Window): LanguageEnvironment {
  return {
    requestedLanguageParameter: new URLSearchParams(browserWindow.location.search).get(
      languageQueryParameterName,
    ),
    storedLanguage: readStoredLanguage(browserWindow.localStorage),
    browserLanguages: browserWindow.navigator.languages,
  };
}
