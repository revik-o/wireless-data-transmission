export interface LanguageEnvironment {
  readonly requestedLanguageParameter: string | null;
  readonly browserLanguages: readonly string[];
}
