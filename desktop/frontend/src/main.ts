import { bootstrapApplication } from '@angular/platform-browser';
import { ApplicationRoot } from './app/application-root';
import { createApplicationConfiguration } from './app/create-application-configuration';
import { startApplication } from './app/start-application';
import { createStartupReporter } from './app/startup/create-startup-reporter';
import { describeStartupFailure } from './app/startup/describe-startup-failure';
import { watchContentSecurityPolicyViolations } from './app/startup/watch-content-security-policy-violations';
import { watchFirstContentfulPaint } from './app/startup/watch-first-contentful-paint';
import { watchStartupErrors } from './app/startup/watch-startup-errors';

const startupReporter = createStartupReporter();
watchContentSecurityPolicyViolations(document, startupReporter);
const stopWatchingStartupErrors = watchStartupErrors(window, startupReporter);
watchFirstContentfulPaint(window, startupReporter);

startApplication(window, startupReporter, (language) =>
  bootstrapApplication(ApplicationRoot, createApplicationConfiguration(language, startupReporter)),
)
  .then(stopWatchingStartupErrors)
  .catch((startupFailure: unknown) => {
    stopWatchingStartupErrors();
    startupReporter.reportFailure(describeStartupFailure(startupFailure));
    console.error('The application failed to start', startupFailure);
  });
