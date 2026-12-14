import { SupportedLanguage } from './supported-language';

export interface LanguageEnvironment {
  readonly requestedLanguageParameter: string | null;
  readonly storedLanguage: SupportedLanguage | null;
  readonly browserLanguages: readonly string[];
}
