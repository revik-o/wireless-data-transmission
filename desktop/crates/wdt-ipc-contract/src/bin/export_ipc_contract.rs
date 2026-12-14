use wdt_ipc_contract::{ContractError, TypescriptBindings};

fn main() -> Result<(), ContractError> {
    TypescriptBindings::write_committed_file()
}
