import { bootstrapApplication } from '@angular/platform-browser';
import { ApplicationRoot } from './app/application-root';
import { createApplicationConfiguration } from './app/create-application-configuration';
import { startApplication } from './app/start-application';

startApplication(window, (language) =>
  bootstrapApplication(ApplicationRoot, createApplicationConfiguration(language)),
).catch((startupFailure: unknown) => {
  console.error('The application failed to start', startupFailure);
});
