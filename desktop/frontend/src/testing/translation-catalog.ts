export interface TranslationCatalog {
  readonly locale: string;
  readonly translations: Readonly<Record<string, string>>;
}
