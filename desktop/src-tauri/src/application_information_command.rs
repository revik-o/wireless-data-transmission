use wdt_ipc_contract::{ApplicationInformation, ApplicationPlatform, CommandFailure};

pub fn current_platform() -> ApplicationPlatform {
    if cfg!(target_os = "windows") {
        ApplicationPlatform::Windows
    } else {
        ApplicationPlatform::Linux
    }
}

#[tauri::command]
pub async fn get_application_information() -> Result<ApplicationInformation, CommandFailure> {
    Ok(ApplicationInformation::new(
        env!("CARGO_PKG_VERSION").to_owned(),
        current_platform(),
    ))
}

#[cfg(test)]
mod tests {
    use super::get_application_information;

    #[tokio::test]
    async fn reports_the_crate_version_and_a_supported_platform() {
        let information = get_application_information().await.unwrap();

        assert_eq!(information.version(), env!("CARGO_PKG_VERSION"));
        assert_eq!(information.version(), "2.0.0");
    }
}
