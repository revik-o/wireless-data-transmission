import { TestBed } from '@angular/core/testing';
import { FakeWindowControls } from '../../testing/fake-window-controls';
import { RecordingIpcTransport } from '../../testing/recording-ipc-transport';
import { windowControlsToken } from '../bridge/window-controls';
import { StartupReporter, startupReporterToken } from '../startup/startup-reporter';
import { TitleBar } from './title-bar';

describe('TitleBar', () => {
  let fakeWindowControls: FakeWindowControls;
  let recordingIpcTransport: RecordingIpcTransport;
  let titleBarElement: HTMLElement;

  async function render(): Promise<void> {
    fakeWindowControls = new FakeWindowControls();
    recordingIpcTransport = new RecordingIpcTransport();
    TestBed.configureTestingModule({
      providers: [
        { provide: windowControlsToken, useValue: fakeWindowControls },
        { provide: startupReporterToken, useValue: new StartupReporter(recordingIpcTransport) },
      ],
    });
    const fixture = TestBed.createComponent(TitleBar);
    await fixture.whenStable();
    titleBarElement = fixture.nativeElement as HTMLElement;
  }

  function pressMouse(target: Element, detail: number): MouseEvent {
    const mouseEvent = new MouseEvent('mousedown', { bubbles: true, cancelable: true, detail });
    target.dispatchEvent(mouseEvent);
    return mouseEvent;
  }

  test('is a deep drag region with three named window buttons', async () => {
    await render();

    expect(titleBarElement.querySelector('header')?.getAttribute('data-tauri-drag-region')).toBe(
      'deep',
    );
    expect(
      Array.from(titleBarElement.querySelectorAll('button'), (button) =>
        button.getAttribute('aria-label'),
      ),
    ).toEqual(['Minimize', 'Maximize', 'Close window']);
  });

  test.each([
    ['Minimize', 'minimize'],
    ['Maximize', 'toggleMaximize'],
    ['Close window', 'close'],
  ])('the %s button asks the window to %s', async (label, request) => {
    await render();

    titleBarElement.querySelector<HTMLButtonElement>(`button[aria-label="${label}"]`)?.click();

    expect(fakeWindowControls.requests).toEqual([request]);
  });

  test('reports that the title bar rendered', async () => {
    await render();

    expect(recordingIpcTransport.invocations[0]?.argument).toEqual({ mark: 'titleBarRendered' });
  });

  test('a double click on the bar toggles maximize and stops the event before it reaches Tauri', async () => {
    await render();
    const documentListener = vi.fn();
    document.addEventListener('mousedown', documentListener);
    document.body.appendChild(titleBarElement);

    const mouseEvent = pressMouse(titleBarElement.querySelector('.lockup-name') as Element, 2);

    document.removeEventListener('mousedown', documentListener);
    expect(fakeWindowControls.requests).toEqual(['toggleMaximize']);
    expect(mouseEvent.defaultPrevented).toBe(true);
    expect(documentListener).not.toHaveBeenCalled();
  });

  test('a single press is left to the Tauri drag handler', async () => {
    await render();
    document.body.appendChild(titleBarElement);
    const documentListener = vi.fn();
    document.addEventListener('mousedown', documentListener);

    pressMouse(titleBarElement.querySelector('.lockup-name') as Element, 1);

    document.removeEventListener('mousedown', documentListener);
    expect(fakeWindowControls.requests).toEqual([]);
    expect(documentListener).toHaveBeenCalledTimes(1);
  });

  test('a double press on a window button does not also toggle maximize from the bar', async () => {
    await render();

    pressMouse(titleBarElement.querySelector('button[aria-label="Minimize"]') as Element, 2);

    expect(fakeWindowControls.requests).toEqual([]);
  });

  afterEach(() => {
    titleBarElement.remove();
  });
});
