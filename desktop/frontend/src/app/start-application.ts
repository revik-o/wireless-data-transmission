import { loadTranslationsFor } from './localization/load-translations-for';
import { readLanguageEnvironment } from './localization/read-language-environment';
import { resolveStartupLanguage } from './localization/resolve-startup-language';
import { SupportedLanguage } from './localization/supported-language';
import { StartupReporter } from './startup/startup-reporter';

export type ApplicationBootstrap<Result> = (language: SupportedLanguage) => Promise<Result>;

export async function startApplication<Result>(
  browserWindow: Window,
  startupReporter: StartupReporter,
  bootstrapApplicationRoot: ApplicationBootstrap<Result>,
): Promise<Result> {
  const language = resolveStartupLanguage(readLanguageEnvironment(browserWindow));
  await loadTranslationsFor(language);
  startupReporter.reportMark('translationsLoaded');
  const bootstrappedApplication = await bootstrapApplicationRoot(language);
  startupReporter.reportMark('applicationBootstrapped');
  return bootstrappedApplication;
}
