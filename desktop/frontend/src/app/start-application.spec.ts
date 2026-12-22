import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { bootstrapApplication } from '@angular/platform-browser';
import { clearTranslations } from '@angular/localize';
import { ApplicationRoot } from './application-root';
import { BrowserFakeIpcTransport } from './bridge/browser-fake-ipc-transport';
import { ipcCommandNames } from './bridge/generated/ipc-contract';
import { ipcTransportToken } from './bridge/ipc-transport-token';
import { createApplicationConfiguration } from './create-application-configuration';
import { PlaceholderScreen } from './placeholder/placeholder-screen';
import { loadTranslationsFor } from './localization/load-translations-for';
import { startApplication } from './start-application';
import { StartupReporter } from './startup/startup-reporter';
import { RecordingIpcTransport } from '../testing/recording-ipc-transport';

function translatedLanguageLabel(): string {
  return $localize`:@@languagePickerLabel:Language`;
}

describe('startApplication in Russian', () => {
  let recordingIpcTransport: RecordingIpcTransport;
  let startupReporter: StartupReporter;

  beforeEach(() => {
    recordingIpcTransport = new RecordingIpcTransport();
    startupReporter = new StartupReporter(recordingIpcTransport);
  });

  beforeAll(() => {
    window.history.replaceState(null, '', '/?language=ru');
  });

  afterAll(() => {
    window.history.replaceState(null, '', '/');
    clearTranslations();
  });

  test('loads the translations before the application is bootstrapped', async () => {
    clearTranslations();
    const labelsSeenAtBootstrap: string[] = [];

    await startApplication(window, startupReporter, async () => {
      labelsSeenAtBootstrap.push(translatedLanguageLabel());
    });

    expect(labelsSeenAtBootstrap).toEqual(['Язык']);
  });

  test('reports the translations mark before and the bootstrap mark after the bootstrap', async () => {
    let reportsSeenAtBootstrap = -1;

    await startApplication(window, startupReporter, async () => {
      reportsSeenAtBootstrap = recordingIpcTransport.invocations.length;
    });

    expect(reportsSeenAtBootstrap).toBe(1);
    expect(
      recordingIpcTransport.invocations.map((invocation) => invocation.argument['mark']),
    ).toEqual(['translationsLoaded', 'applicationBootstrapped']);
  });

  test('passes the resolved language to the bootstrap', async () => {
    const languages: string[] = [];

    await startApplication(window, startupReporter, async (language) => {
      languages.push(language);
    });

    expect(languages).toEqual(['ru']);
  });

  test('the bootstrapped application shows Russian text, a Russian plural and a Russian select message', async () => {
    const rootElement = document.createElement('wdt-application-root');
    document.body.appendChild(rootElement);

    const bootstrappedApplication = await startApplication(window, startupReporter, (language) =>
      bootstrapApplication(
        ApplicationRoot,
        createApplicationConfiguration(language, startupReporter),
      ),
    );
    await bootstrappedApplication.whenStable();
    (rootElement.querySelector('button.primary-action') as HTMLButtonElement).click();
    await bootstrappedApplication.whenStable();

    expect(rootElement.querySelector('h2')?.textContent).toBe('Тестовая передача');
    expect(rootElement.querySelector('[data-testid="transfer-state"]')?.textContent.trim()).toBe(
      'Завершено',
    );
    expect(
      rootElement.querySelector('[data-testid="transfer-item-count"]')?.textContent.trim(),
    ).toBe('3 файла');
    expect(document.documentElement.lang).toBe('ru');

    bootstrappedApplication.destroy();
    rootElement.remove();
  });
});

describe('Russian plural forms after startup', () => {
  beforeAll(async () => {
    await loadTranslationsFor('ru');
  });

  afterAll(() => {
    clearTranslations();
  });

  test.each([
    [1, '1 файл'],
    [2, '2 файла'],
    [5, '5 файлов'],
    [21, '21 файл'],
    [0, 'Нет файлов'],
  ])('renders %i files with the Russian plural form "%s"', async (itemCount, expectedText) => {
    const browserFakeIpcTransport = new BrowserFakeIpcTransport();
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, () => ({
      transferIdentifier: 'transfer-one',
      itemCount,
      totalBytes: 0,
    }));
    TestBed.configureTestingModule({
      providers: [
        { provide: ipcTransportToken, useValue: browserFakeIpcTransport },
        { provide: LOCALE_ID, useValue: 'ru' },
      ],
    });
    const fixture = TestBed.createComponent(PlaceholderScreen);
    const element = fixture.nativeElement as HTMLElement;
    await fixture.whenStable();

    (element.querySelector('button.primary-action') as HTMLButtonElement).click();
    await fixture.whenStable();

    expect(element.querySelector('[data-testid="transfer-item-count"]')?.textContent.trim()).toBe(
      expectedText,
    );
  });
});
