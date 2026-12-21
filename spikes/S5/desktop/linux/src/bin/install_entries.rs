use std::path::PathBuf;
use std::process::ExitCode;

use wdt_spike_s5_linux::file_manager_entry::FileManager;
use wdt_spike_s5_linux::private_home::PrivateHome;
use wdt_spike_s5_linux::spike_error::SpikeError;

fn run(root: PathBuf) -> Result<(), SpikeError> {
    let private_home = PrivateHome::create(&root)?;
    for file_manager in FileManager::ALL {
        println!("{}", private_home.install(file_manager)?.display());
    }
    Ok(())
}

fn main() -> ExitCode {
    let Some(root) = std::env::args_os().nth(1).map(PathBuf::from) else {
        eprintln!("usage: s5-install-entries <private root inside the temporary folder>");
        return ExitCode::FAILURE;
    };
    match run(root) {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}
