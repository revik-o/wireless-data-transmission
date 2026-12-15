import { APP_BASE_HREF } from '@angular/common';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { ApplicationRoot } from './application-root';
import { BackendReadiness } from './bridge/generated/ipc-contract';
import { ipcCommandNames } from './bridge/ipc-command-names';
import { ipcEventNames } from './bridge/ipc-event-names';
import { ipcTransportToken } from './bridge/ipc-transport-token';
import { windowControlsToken } from './bridge/window-controls';
import { applicationRoutes } from './routing/application-routes';
import { StartupHandover } from './startup/startup-handover';
import { slowStartNoticeDelayMilliseconds } from './startup/slow-start-notice-delay';
import { StartupReporter, startupReporterToken } from './startup/startup-reporter';
import { startupSplashFadeMilliseconds } from './startup/startup-splash-elements';
import { createSplashElements } from '../testing/create-splash-elements';
import { FakeWindowControls } from '../testing/fake-window-controls';
import { RecordingIpcTransport } from '../testing/recording-ipc-transport';

const slowNoticeDelayForTests = 40;

describe('ApplicationRoot startup handover', () => {
  let recordingIpcTransport: RecordingIpcTransport;
  let fakeWindowControls: FakeWindowControls;
  let removeSplashElements: () => void;
  let rootElement: HTMLElement;
  let fixture: ComponentFixture<ApplicationRoot>;

  async function startWith(initialReadiness: BackendReadiness): Promise<void> {
    recordingIpcTransport = new RecordingIpcTransport();
    recordingIpcTransport.respondTo(ipcCommandNames.getBackendReadiness, () => initialReadiness);
    fakeWindowControls = new FakeWindowControls();
    TestBed.configureTestingModule({
      providers: [
        provideRouter(applicationRoutes),
        { provide: APP_BASE_HREF, useValue: '/' },
        { provide: ipcTransportToken, useValue: recordingIpcTransport },
        { provide: windowControlsToken, useValue: fakeWindowControls },
        { provide: startupReporterToken, useValue: new StartupReporter(recordingIpcTransport) },
        { provide: slowStartNoticeDelayMilliseconds, useValue: slowNoticeDelayForTests },
      ],
    });
    await TestBed.inject(Router).navigateByUrl('/');
    fixture = TestBed.createComponent(ApplicationRoot);
    rootElement = fixture.nativeElement as HTMLElement;
    await fixture.whenStable();
  }

  function reportedMarks(): unknown[] {
    return recordingIpcTransport
      .invocationsOf(ipcCommandNames.reportFrontendStartupMark)
      .map((invocation) => invocation.argument['mark']);
  }

  function splashElement(): HTMLElement | null {
    return document.getElementById('startup-splash');
  }

  beforeEach(() => {
    removeSplashElements = createSplashElements();
  });

  afterEach(() => {
    removeSplashElements();
  });

  test('draws the title bar and the real window buttons while the backend is starting', async () => {
    await startWith({ type: 'starting' });

    const minimizeButton = rootElement.querySelector<HTMLButtonElement>(
      'button[aria-label="Minimize"]',
    );
    minimizeButton?.click();

    expect(rootElement.querySelector('wdt-title-bar')).not.toBeNull();
    expect(fakeWindowControls.requests).toEqual(['minimize']);
    expect(rootElement.querySelector('wdt-placeholder-screen')).toBeNull();
    expect(splashElement()).not.toBeNull();
    expect(reportedMarks()).toEqual(['titleBarRendered']);
  });

  test('keeps the splash until ready, then renders the first screen and fades the splash out', async () => {
    await startWith({ type: 'starting' });

    recordingIpcTransport.publish(ipcEventNames.backendReadinessChanged, { type: 'ready' });
    await fixture.whenStable();

    expect(rootElement.querySelector('wdt-placeholder-screen')).not.toBeNull();
    await vi.waitFor(() => expect(splashElement()?.dataset['state']).toBe('dismissing'));
    await vi.waitFor(() => expect(splashElement()).toBeNull(), {
      timeout: startupSplashFadeMilliseconds * 10,
    });
    await vi.waitFor(() =>
      expect(reportedMarks()).toEqual(['titleBarRendered', 'mainInterfaceInteractive']),
    );
  });

  test('shows the starting notice only after the delay while the backend is still starting', async () => {
    await startWith({ type: 'starting' });
    const statusElement = document.getElementById('startup-splash-status');

    expect(statusElement?.textContent).toBe('');
    await vi.waitFor(() => expect(statusElement?.textContent).toBe('Starting…'), {
      timeout: 1_000,
    });
  });

  test('never shows the starting notice when the backend is ready before the delay', async () => {
    await startWith({ type: 'ready' });
    vi.useFakeTimers();

    await vi.advanceTimersByTimeAsync(slowNoticeDelayForTests * 2);
    vi.useRealTimers();

    expect(document.getElementById('startup-splash-status')?.textContent ?? '').toBe('');
  });

  test('reports the interactive mark once even when the outlet activates again', async () => {
    await startWith({ type: 'ready' });
    await vi.waitFor(() => expect(reportedMarks()).toContain('mainInterfaceInteractive'));

    TestBed.inject(StartupHandover).firstScreenActivated();
    await fixture.whenStable();

    expect(reportedMarks().filter((mark) => mark === 'mainInterfaceInteractive')).toHaveLength(1);
  });

  test('shows the failure view with the error code and a close action when the backend fails', async () => {
    await startWith({ type: 'failed', errorCode: 'nodeStartFailed' });

    expect(rootElement.querySelector('[data-testid="startup-failure-code"]')?.textContent).toBe(
      'nodeStartFailed',
    );
    expect(rootElement.querySelector('wdt-placeholder-screen')).toBeNull();
    rootElement.querySelector<HTMLButtonElement>('.close-action')?.click();
    expect(fakeWindowControls.requests).toEqual(['close']);
    await vi.waitFor(() => expect(splashElement()).toBeNull(), {
      timeout: startupSplashFadeMilliseconds * 10,
    });
    expect(reportedMarks()).toEqual(['titleBarRendered']);
  });

  test('shows the failure view when the failure event arrives after the start', async () => {
    await startWith({ type: 'starting' });

    recordingIpcTransport.publish(ipcEventNames.backendReadinessChanged, {
      type: 'failed',
      errorCode: 'nodeStartFailed',
    });
    await fixture.whenStable();

    expect(rootElement.querySelector('[data-testid="startup-failure-code"]')).not.toBeNull();
  });
});
