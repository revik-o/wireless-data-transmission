use clap::Parser;

#[derive(Parser)]
#[command(name = "wdt-cli", version)]
struct CommandLine {}

fn main() {
    CommandLine::parse();
}
