import { APP_BASE_HREF } from '@angular/common';
import {
  ApplicationConfig,
  LOCALE_ID,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
} from '@angular/core';
import { provideRouter } from '@angular/router';
import { provideIpcTransport } from './bridge/ipc-transport-provider';
import { provideWindowControls } from './bridge/window-controls-provider';
import { provideDocumentLanguage } from './document-language-initializer';
import { SupportedLanguage } from './localization/supported-language';
import { applicationRoutes } from './routing/application-routes';
import { StartupReporter, startupReporterToken } from './startup/startup-reporter';

export function createApplicationConfiguration(
  language: SupportedLanguage,
  startupReporter: StartupReporter,
): ApplicationConfig {
  return {
    providers: [
      provideBrowserGlobalErrorListeners(),
      provideZonelessChangeDetection(),
      { provide: APP_BASE_HREF, useValue: '/' },
      { provide: LOCALE_ID, useValue: language },
      { provide: startupReporterToken, useValue: startupReporter },
      provideRouter(applicationRoutes),
      provideDocumentLanguage(),
      provideIpcTransport(),
      provideWindowControls(),
    ],
  };
}
