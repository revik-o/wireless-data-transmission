import { Injectable, LOCALE_ID, inject } from '@angular/core';
import { PageReloader } from './page-reloader';
import { SupportedLanguage, isSupportedLanguage } from './supported-language';

@Injectable({ providedIn: 'root' })
export class LanguageSwitcher {
  private readonly pageReloader = inject(PageReloader);
  private readonly localeIdentifier = inject(LOCALE_ID);

  readonly currentLanguage: SupportedLanguage = isSupportedLanguage(this.localeIdentifier)
    ? this.localeIdentifier
    : 'en';

  switchTo(language: SupportedLanguage): void {
    this.pageReloader.reloadWithLanguage(language);
  }
}
