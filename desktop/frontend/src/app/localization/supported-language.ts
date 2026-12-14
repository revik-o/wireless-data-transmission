export const supportedLanguages = ['en', 'ru', 'uk'] as const;

export type SupportedLanguage = (typeof supportedLanguages)[number];

export function isSupportedLanguage(candidate: unknown): candidate is SupportedLanguage {
  return supportedLanguages.some((supportedLanguage) => supportedLanguage === candidate);
}
