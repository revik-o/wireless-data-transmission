import { StartupReporter } from './startup-reporter';

const inlineResourceName = 'inline';

export function watchContentSecurityPolicyViolations(
  browserDocument: Document,
  startupReporter: StartupReporter,
): void {
  browserDocument.addEventListener('securitypolicyviolation', (violation) => {
    startupReporter.reportContentSecurityPolicyViolation(
      violation.violatedDirective,
      violation.blockedURI === '' ? inlineResourceName : violation.blockedURI,
    );
  });
}
