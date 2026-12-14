import { DOCUMENT } from '@angular/common';
import { Injectable, LOCALE_ID, inject } from '@angular/core';
import { PageReloader } from './page-reloader';
import { storeLanguage } from './language-preference-storage';
import { SupportedLanguage, isSupportedLanguage } from './supported-language';

@Injectable({ providedIn: 'root' })
export class LanguageSwitcher {
  private readonly document = inject(DOCUMENT);
  private readonly pageReloader = inject(PageReloader);
  private readonly localeIdentifier = inject(LOCALE_ID);

  readonly currentLanguage: SupportedLanguage = isSupportedLanguage(this.localeIdentifier)
    ? this.localeIdentifier
    : 'en';

  switchTo(language: SupportedLanguage): void {
    const storage = this.document.defaultView?.localStorage;
    if (storage === undefined) {
      throw new Error('Language cannot be stored without a browser window');
    }
    storeLanguage(storage, language);
    this.pageReloader.reloadWithoutLanguageParameter();
  }
}
