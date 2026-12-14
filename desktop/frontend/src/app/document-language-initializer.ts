import { DOCUMENT } from '@angular/common';
import {
  EnvironmentProviders,
  LOCALE_ID,
  inject,
  provideEnvironmentInitializer,
} from '@angular/core';

export function provideDocumentLanguage(): EnvironmentProviders {
  return provideEnvironmentInitializer(() => {
    inject(DOCUMENT).documentElement.lang = inject(LOCALE_ID);
  });
}
