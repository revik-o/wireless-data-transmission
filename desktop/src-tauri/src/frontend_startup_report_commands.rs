use std::sync::Arc;

use tauri::State;
use wdt_ipc_contract::{
    CommandFailure, ContentSecurityPolicyViolationReport, FirstContentfulPaintReport, FrontendStartupFailureReport,
    FrontendStartupMark,
};

use crate::{FrontendReportState, StartupMark, StartupMarks};

#[tauri::command]
pub async fn report_frontend_startup_mark(
    mark: FrontendStartupMark,
    startup_marks: State<'_, Arc<StartupMarks>>,
    frontend_report: State<'_, Arc<FrontendReportState>>,
) -> Result<(), CommandFailure> {
    startup_marks.record(StartupMark::from(mark));
    if mark == FrontendStartupMark::ApplicationBootstrapped {
        frontend_report.report_bootstrapped();
    }
    Ok(())
}

#[tauri::command]
pub async fn report_first_contentful_paint(
    report: FirstContentfulPaintReport,
    startup_marks: State<'_, Arc<StartupMarks>>,
) -> Result<(), CommandFailure> {
    startup_marks.record_first_contentful_paint(&report);
    Ok(())
}

#[tauri::command]
pub async fn report_content_security_policy_violation(
    report: ContentSecurityPolicyViolationReport,
    startup_marks: State<'_, Arc<StartupMarks>>,
) -> Result<(), CommandFailure> {
    startup_marks.record_content_security_policy_violation(&report);
    Ok(())
}

#[tauri::command]
pub async fn report_frontend_startup_failure(
    report: FrontendStartupFailureReport,
    frontend_report: State<'_, Arc<FrontendReportState>>,
) -> Result<(), CommandFailure> {
    tracing::error!(
        error_text = report.error_message().as_text(),
        "the frontend failed to start"
    );
    frontend_report.report_failure(report.error_message().clone());
    Ok(())
}
