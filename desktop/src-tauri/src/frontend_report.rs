use wdt_ipc_contract::DiagnosticText;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum FrontendReport {
    Pending,
    Bootstrapped,
    Failed { error_message: DiagnosticText },
}
