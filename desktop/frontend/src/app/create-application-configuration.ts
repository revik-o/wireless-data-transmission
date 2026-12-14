import {
  ApplicationConfig,
  LOCALE_ID,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
} from '@angular/core';
import { provideIpcTransport } from './bridge/ipc-transport-provider';
import { provideDocumentLanguage } from './document-language-initializer';
import { SupportedLanguage } from './localization/supported-language';

export function createApplicationConfiguration(language: SupportedLanguage): ApplicationConfig {
  return {
    providers: [
      provideBrowserGlobalErrorListeners(),
      provideZonelessChangeDetection(),
      { provide: LOCALE_ID, useValue: language },
      provideDocumentLanguage(),
      provideIpcTransport(),
    ],
  };
}
