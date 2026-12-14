import { loadTranslationsFor } from './localization/load-translations-for';
import { readLanguageEnvironment } from './localization/read-language-environment';
import { resolveStartupLanguage } from './localization/resolve-startup-language';
import { SupportedLanguage } from './localization/supported-language';

export type ApplicationBootstrap<Result> = (language: SupportedLanguage) => Promise<Result>;

export async function startApplication<Result>(
  browserWindow: Window,
  bootstrapApplicationRoot: ApplicationBootstrap<Result>,
): Promise<Result> {
  const language = resolveStartupLanguage(readLanguageEnvironment(browserWindow));
  await loadTranslationsFor(language);
  return bootstrapApplicationRoot(language);
}
