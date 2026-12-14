import { registerLocaleData } from '@angular/common';
import { loadTranslations } from '@angular/localize';
import { SupportedLanguage } from './supported-language';

const localeDataLoaders = {
  ru: () => import('@angular/common/locales/ru'),
  uk: () => import('@angular/common/locales/uk'),
};

const translationCatalogLoaders = {
  ru: () => import('../../locale/messages.ru.json'),
  uk: () => import('../../locale/messages.uk.json'),
};

export async function loadTranslationsFor(language: SupportedLanguage): Promise<void> {
  if (language === 'en') {
    return;
  }
  const [localeData, translationCatalog] = await Promise.all([
    localeDataLoaders[language](),
    translationCatalogLoaders[language](),
  ]);
  registerLocaleData(localeData.default, language);
  loadTranslations(translationCatalog.translations);
}
