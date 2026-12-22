import { RecordingIpcTransport } from '../../testing/recording-ipc-transport';
import { ipcCommandNames } from '../bridge/generated/ipc-contract';
import { StartupReporter } from './startup-reporter';
import { watchContentSecurityPolicyViolations } from './watch-content-security-policy-violations';

describe('watchContentSecurityPolicyViolations', () => {
  function dispatchViolation(violatedDirective: string, blockedURI: string): void {
    const violation = new Event('securitypolicyviolation');
    Object.assign(violation, { violatedDirective, blockedURI });
    document.dispatchEvent(violation);
  }

  test('reports each violation with its directive and blocked resource', () => {
    const recordingIpcTransport = new RecordingIpcTransport();
    watchContentSecurityPolicyViolations(document, new StartupReporter(recordingIpcTransport));

    dispatchViolation('style-src-elem', 'inline');
    dispatchViolation('img-src', 'https://example.invalid/logo.png');

    expect(
      recordingIpcTransport
        .invocationsOf(ipcCommandNames.reportContentSecurityPolicyViolation)
        .map((invocation) => invocation.argument['report']),
    ).toEqual([
      { violatedDirective: 'style-src-elem', blockedResource: 'inline' },
      { violatedDirective: 'img-src', blockedResource: 'https://example.invalid/logo.png' },
    ]);
  });

  test('names an empty blocked resource inline', () => {
    const recordingIpcTransport = new RecordingIpcTransport();
    watchContentSecurityPolicyViolations(document, new StartupReporter(recordingIpcTransport));

    dispatchViolation('style-src-attr', '');

    expect(recordingIpcTransport.invocations[0]?.argument['report']).toEqual({
      violatedDirective: 'style-src-attr',
      blockedResource: 'inline',
    });
  });
});
