import { RecordingIpcTransport } from '../../testing/recording-ipc-transport';
import { ipcCommandNames } from '../bridge/generated/ipc-contract';
import { StartupReporter } from './startup-reporter';

describe('StartupReporter', () => {
  let recordingIpcTransport: RecordingIpcTransport;
  let startupReporter: StartupReporter;

  beforeEach(() => {
    recordingIpcTransport = new RecordingIpcTransport();
    startupReporter = new StartupReporter(recordingIpcTransport);
  });

  test('reports a startup mark under the contract argument name', () => {
    startupReporter.reportMark('titleBarRendered');

    expect(recordingIpcTransport.invocations).toEqual([
      {
        commandName: ipcCommandNames.reportFrontendStartupMark,
        argument: { mark: 'titleBarRendered' },
      },
    ]);
  });

  test('reports the first contentful paint as two whole microsecond numbers', () => {
    startupReporter.reportFirstContentfulPaint(57.4126, 120.0004);

    expect(recordingIpcTransport.invocations).toEqual([
      {
        commandName: ipcCommandNames.reportFirstContentfulPaint,
        argument: {
          report: { paintStartTimeMicroseconds: 57_413, reportedAtMicroseconds: 120_000 },
        },
      },
    ]);
  });

  test('reports a content security policy violation with its directive and resource', () => {
    startupReporter.reportContentSecurityPolicyViolation('style-src-elem', 'inline');

    expect(recordingIpcTransport.invocations).toEqual([
      {
        commandName: ipcCommandNames.reportContentSecurityPolicyViolation,
        argument: { report: { violatedDirective: 'style-src-elem', blockedResource: 'inline' } },
      },
    ]);
  });

  test('reports a failure before the application is bootstrapped', () => {
    startupReporter.reportFailure('TypeError: broken');

    expect(recordingIpcTransport.invocations).toEqual([
      {
        commandName: ipcCommandNames.reportFrontendStartupFailure,
        argument: { report: { errorMessage: 'TypeError: broken' } },
      },
    ]);
  });

  test('stops reporting failures once the application is bootstrapped', () => {
    startupReporter.reportMark('applicationBootstrapped');

    startupReporter.reportFailure('late error');

    expect(
      recordingIpcTransport.invocationsOf(ipcCommandNames.reportFrontendStartupFailure),
    ).toEqual([]);
  });

  test('reports only the first failure', () => {
    startupReporter.reportFailure('first');
    startupReporter.reportFailure('second');

    expect(
      recordingIpcTransport
        .invocationsOf(ipcCommandNames.reportFrontendStartupFailure)
        .map((invocation) => invocation.argument['report']),
    ).toEqual([{ errorMessage: 'first' }]);
  });

  test('swallows a rejected report because nothing can be done about it', async () => {
    const rejectedReports: unknown[] = [];
    const onUnhandledRejection = (rejection: PromiseRejectionEvent): void => {
      rejectedReports.push(rejection.reason);
    };
    window.addEventListener('unhandledrejection', onUnhandledRejection);

    vi.useFakeTimers();
    startupReporter.reportMark('translationsLoaded');
    await vi.advanceTimersByTimeAsync(0);
    vi.useRealTimers();

    window.removeEventListener('unhandledrejection', onUnhandledRejection);
    expect(rejectedReports).toEqual([]);
  });
});
