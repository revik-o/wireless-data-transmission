import { StartupReporter } from './startup-reporter';

const firstContentfulPaintName = 'first-contentful-paint';

export function watchFirstContentfulPaint(
  browserWindow: Window,
  startupReporter: StartupReporter,
): void {
  const supportedEntryTypes: readonly string[] = PerformanceObserver.supportedEntryTypes;
  if (!supportedEntryTypes.includes('paint')) {
    return;
  }
  const paintObserver = new PerformanceObserver((entryList) => {
    const firstContentfulPaint = entryList
      .getEntries()
      .find((entry) => entry.name === firstContentfulPaintName);
    if (firstContentfulPaint === undefined) {
      return;
    }
    paintObserver.disconnect();
    startupReporter.reportFirstContentfulPaint(
      firstContentfulPaint.startTime,
      browserWindow.performance.now(),
    );
  });
  paintObserver.observe({ type: 'paint', buffered: true });
}
