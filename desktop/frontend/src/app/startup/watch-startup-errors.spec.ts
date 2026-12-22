import { RecordingIpcTransport } from '../../testing/recording-ipc-transport';
import { ipcCommandNames } from '../bridge/generated/ipc-contract';
import { StartupReporter } from './startup-reporter';
import { watchStartupErrors } from './watch-startup-errors';

describe('watchStartupErrors', () => {
  let recordingIpcTransport: RecordingIpcTransport;
  let startupReporter: StartupReporter;
  let stopWatching: () => void;

  function reportedMessages(): unknown[] {
    return recordingIpcTransport
      .invocationsOf(ipcCommandNames.reportFrontendStartupFailure)
      .map((invocation) => invocation.argument['report']);
  }

  const keepErrorsOutOfTheTestRunner = (errorEvent: ErrorEvent): void =>
    errorEvent.preventDefault();

  function dispatchError(message: string): void {
    window.dispatchEvent(new ErrorEvent('error', { error: new RangeError(message) }));
  }

  beforeEach(() => {
    recordingIpcTransport = new RecordingIpcTransport();
    startupReporter = new StartupReporter(recordingIpcTransport);
    window.addEventListener('error', keepErrorsOutOfTheTestRunner);
    stopWatching = watchStartupErrors(window, startupReporter);
  });

  afterEach(() => {
    stopWatching();
    window.removeEventListener('error', keepErrorsOutOfTheTestRunner);
  });

  test('reports an uncaught error with its name and message', () => {
    dispatchError('out of range');

    expect(reportedMessages()).toEqual([{ errorMessage: 'RangeError: out of range' }]);
  });

  test('reports an unhandled rejection with a text reason', () => {
    const rejection = new Event('unhandledrejection');
    Object.assign(rejection, { reason: 'translations missing' });
    window.dispatchEvent(rejection);

    expect(reportedMessages()).toEqual([{ errorMessage: 'translations missing' }]);
  });

  test('sends nothing for a second error because the listeners are removed after the first', () => {
    dispatchError('first');
    dispatchError('second');
    const rejection = new Event('unhandledrejection');
    Object.assign(rejection, { reason: 'third' });
    window.dispatchEvent(rejection);

    expect(reportedMessages()).toEqual([{ errorMessage: 'RangeError: first' }]);
    expect(recordingIpcTransport.invocations).toHaveLength(1);
  });

  test('sends nothing for an error after the application is bootstrapped', () => {
    startupReporter.reportMark('applicationBootstrapped');
    const invocationsBefore = recordingIpcTransport.invocations.length;

    dispatchError('late');

    expect(recordingIpcTransport.invocations).toHaveLength(invocationsBefore);
  });

  test('sends nothing after the returned stop function was called', () => {
    stopWatching();

    dispatchError('after stop');

    expect(recordingIpcTransport.invocations).toEqual([]);
  });
});
