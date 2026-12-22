import { RecordingIpcTransport } from '../../testing/recording-ipc-transport';
import { ipcCommandNames } from '../bridge/generated/ipc-contract';
import { StartupReporter } from './startup-reporter';
import { watchFirstContentfulPaint } from './watch-first-contentful-paint';

type PaintCallback = (entryList: {
  getEntries: () => { name: string; startTime: number }[];
}) => void;

describe('watchFirstContentfulPaint', () => {
  let paintCallback: PaintCallback | undefined;
  let disconnectCount: number;
  let observedOptions: unknown;

  beforeEach(() => {
    disconnectCount = 0;
    paintCallback = undefined;
    class FakePerformanceObserver {
      static readonly supportedEntryTypes = ['paint'];

      constructor(callback: PaintCallback) {
        paintCallback = callback;
      }

      observe(options: unknown): void {
        observedOptions = options;
      }

      disconnect(): void {
        disconnectCount += 1;
      }
    }
    vi.stubGlobal('PerformanceObserver', FakePerformanceObserver);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  test('observes buffered paint entries and reports the first contentful paint once', () => {
    const recordingIpcTransport = new RecordingIpcTransport();
    const fakeWindow = { performance: { now: () => 200 } } as Window;
    watchFirstContentfulPaint(fakeWindow, new StartupReporter(recordingIpcTransport));

    paintCallback?.({
      getEntries: () => [
        { name: 'first-paint', startTime: 40 },
        { name: 'first-contentful-paint', startTime: 55.5 },
      ],
    });

    expect(observedOptions).toEqual({ type: 'paint', buffered: true });
    expect(disconnectCount).toBe(1);
    expect(
      recordingIpcTransport.invocationsOf(ipcCommandNames.reportFirstContentfulPaint)[0]?.argument,
    ).toEqual({ report: { paintStartTimeMicroseconds: 55_500, reportedAtMicroseconds: 200_000 } });
  });

  test('keeps waiting while only the first paint has happened', () => {
    const recordingIpcTransport = new RecordingIpcTransport();
    watchFirstContentfulPaint(
      { performance: { now: () => 1 } } as Window,
      new StartupReporter(recordingIpcTransport),
    );

    paintCallback?.({ getEntries: () => [{ name: 'first-paint', startTime: 40 }] });

    expect(disconnectCount).toBe(0);
    expect(recordingIpcTransport.invocations).toEqual([]);
  });

  test('does nothing where the paint entry type is not supported', () => {
    vi.stubGlobal('PerformanceObserver', { supportedEntryTypes: [] });
    const recordingIpcTransport = new RecordingIpcTransport();

    watchFirstContentfulPaint(window, new StartupReporter(recordingIpcTransport));

    expect(recordingIpcTransport.invocations).toEqual([]);
  });
});
