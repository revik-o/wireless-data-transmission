import { DOCUMENT } from '@angular/common';
import { Injectable, inject } from '@angular/core';
import { languageQueryParameterName } from './language-query-parameter-name';
import { SupportedLanguage } from './supported-language';

@Injectable({ providedIn: 'root' })
export class PageReloader {
  private readonly document = inject(DOCUMENT);

  reloadWithLanguage(language: SupportedLanguage): void {
    const browserLocation = this.document.defaultView?.location;
    if (browserLocation === undefined) {
      throw new Error('The page cannot be reloaded without a browser window');
    }
    const reloadUrl = new URL(browserLocation.href);
    reloadUrl.searchParams.set(languageQueryParameterName, language);
    browserLocation.replace(reloadUrl.href);
  }
}
