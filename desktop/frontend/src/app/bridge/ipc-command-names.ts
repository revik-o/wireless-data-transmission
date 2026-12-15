export const ipcCommandNames = {
  sendFiles: 'send_files',
  watchTransferProgress: 'watch_transfer_progress',
  getBackendReadiness: 'get_backend_readiness',
  reportFrontendStartupMark: 'report_frontend_startup_mark',
  reportFirstContentfulPaint: 'report_first_contentful_paint',
  reportContentSecurityPolicyViolation: 'report_content_security_policy_violation',
  reportFrontendStartupFailure: 'report_frontend_startup_failure',
} as const;
