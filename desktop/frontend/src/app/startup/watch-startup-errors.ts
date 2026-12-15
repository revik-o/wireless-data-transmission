import { describeStartupFailure } from './describe-startup-failure';
import { StartupReporter } from './startup-reporter';

export function watchStartupErrors(
  browserWindow: Window,
  startupReporter: StartupReporter,
): () => void {
  const stopWatching = (): void => {
    browserWindow.removeEventListener('error', reportError);
    browserWindow.removeEventListener('unhandledrejection', reportRejection);
  };
  const reportError = (errorEvent: ErrorEvent): void => {
    startupReporter.reportFailure(describeStartupFailure(errorEvent.error ?? errorEvent.message));
    stopWatching();
  };
  const reportRejection = (rejectionEvent: PromiseRejectionEvent): void => {
    startupReporter.reportFailure(describeStartupFailure(rejectionEvent.reason));
    stopWatching();
  };
  browserWindow.addEventListener('error', reportError);
  browserWindow.addEventListener('unhandledrejection', reportRejection);
  return stopWatching;
}
