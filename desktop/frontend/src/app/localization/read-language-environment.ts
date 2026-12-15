import { languageQueryParameterName } from './language-query-parameter-name';
import { LanguageEnvironment } from './language-environment';

export function readLanguageEnvironment(browserWindow: Window): LanguageEnvironment {
  return {
    requestedLanguageParameter: new URLSearchParams(browserWindow.location.search).get(
      languageQueryParameterName,
    ),
    browserLanguages: browserWindow.navigator.languages,
  };
}
