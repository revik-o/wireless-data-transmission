use crate::connection::WRITTEN;
use crate::recipes::Behaviour;
use crate::studies::COUNTED_PEERS;

pub enum Finding {
    Silent { recipe: u8, behaviour: Behaviour, closed_fully: Option<bool> },
    Honest { recipe: u8, good: Option<bool> },
    Counted,
    EarlyYes,
    SmallBufferHolds { write_bytes: usize, on_our_side: u64 },
    Unreached(String),
}

fn both(first: Option<bool>, second: Option<bool>) -> Option<bool> {
    match (first, second) {
        (Some(false), _) | (_, Some(false)) => Some(false),
        (Some(true), Some(true)) => Some(true),
        _ => None,
    }
}

fn silent_result(findings: &[Finding], recipe: u8, behaviour: Behaviour) -> Option<bool> {
    findings.iter().find_map(|finding| match finding {
        Finding::Silent { recipe: one, behaviour: peer, closed_fully }
            if (*one, *peer == behaviour) == (recipe, true) =>
        {
            *closed_fully
        }
        _ => None,
    })
}

fn honest_result(findings: &[Finding], recipe: u8) -> Option<bool> {
    findings.iter().find_map(|finding| match finding {
        Finding::Honest { recipe: one, good } if *one == recipe => *good,
        _ => None,
    })
}

const BEHAVIOURS: [Behaviour; 3] = [Behaviour::NeverEnds, Behaviour::EndedBefore, Behaviour::EndsDuringWait];

fn all_endings(findings: &[Finding], recipe: u8) -> Option<bool> {
    BEHAVIOURS.into_iter().map(|behaviour| silent_result(findings, recipe, behaviour)).fold(Some(true), both)
}

fn text(result: Option<bool>) -> &'static str {
    match result {
        Some(true) => "yes",
        Some(false) => "no",
        None => "undecided",
    }
}

fn works(findings: &[Finding], recipe: u8) -> Option<bool> {
    both(all_endings(findings, recipe), honest_result(findings, recipe))
}

fn measured(findings: &[Finding], recipe: u8) -> String {
    let endings = BEHAVIOURS.map(|behaviour| {
        let result = silent_result(findings, recipe, behaviour);
        format!("{}={}", behaviour.name(), text(result))
    });
    let honest = if recipe == 0 { "not-run" } else { text(honest_result(findings, recipe)) };
    format!("closes_fully: {} honest_peer_good={honest}", endings.join(" "))
}

fn row(findings: &[Finding]) -> String {
    match all_endings(findings, 0) {
        Some(false) => return "row 1: recipe 0 does not close fully: stop, question to the owner".to_owned(),
        None => return "none can be named: row 1 is undecided, recipe 0 was not measured in all endings".to_owned(),
        Some(true) => {}
    }
    match works(findings, 2) {
        Some(true) => "row 2: a, recipe 2 on all systems".to_owned(),
        Some(false) => row_if_recipe_2_does_not_work(findings),
        None => format!(
            "none can be named: recipe 2 is undecided ({}). Candidates: row 2 with a, if recipe 2 works; if it does \
             not: {}",
            measured(findings, 2),
            row_if_recipe_2_does_not_work(findings),
        ),
    }
}

fn row_if_recipe_2_does_not_work(findings: &[Finding]) -> String {
    match works(findings, 3) {
        Some(true) => return "row 2: recipe 3 in the place of a, on all systems".to_owned(),
        None => return "none can be named: row 2 is undecided, recipe 3 was not measured".to_owned(),
        Some(false) => {}
    }
    let early = findings.iter().any(|finding| matches!(finding, Finding::EarlyYes));
    let counted = findings.iter().filter(|finding| matches!(finding, Finding::Counted)).count();
    match works(findings, 5) {
        Some(true) if early => {
            return "row 4: b only if what the measured send buffer lets through is small, a yes came too early; \
                    the security reviewer judges it"
                .to_owned();
        }
        Some(true) if counted == COUNTED_PEERS.len() => return "row 3: b".to_owned(),
        Some(true) => return "none can be named: row 3 is undecided, not every kind of peer was counted".to_owned(),
        None => return "none can be named: rows 3 and 4 are undecided, recipe 5 was not measured".to_owned(),
        Some(false) => {}
    }
    match works(findings, 4) {
        Some(true) => "row 5: c with the change of PROTOCOL.md".to_owned(),
        None => "none can be named: row 5 is undecided".to_owned(),
        Some(false) => "row 6: none, d and the question to the owner".to_owned(),
    }
}

pub fn print_summary(findings: &[Finding], unmeasured: &[String]) -> bool {
    println!("summary written={WRITTEN}");
    let mut missing = unmeasured.to_vec();
    for recipe in 0..=5 {
        println!("summary recipe={recipe} {}", measured(findings, recipe));
    }
    for finding in findings {
        match finding {
            Finding::SmallBufferHolds { write_bytes, on_our_side } => {
                println!("summary send_buffer=8192 write_bytes={write_bytes} on_our_side={on_our_side}");
            }
            Finding::Unreached(name) => missing.push(name.clone()),
            Finding::Silent { recipe, behaviour, closed_fully: None } => {
                missing.push(format!("silent-recipe-{recipe}-{}", behaviour.name()));
            }
            Finding::Honest { recipe, good: None } => missing.push(format!("honest-recipe-{recipe}")),
            _ => {}
        }
    }
    let early = findings.iter().any(|finding| matches!(finding, Finding::EarlyYes));
    println!("summary a_yes_came_before_the_peer_had_everything={early}");
    println!("summary not_measured={} {}", missing.len(), missing.join(" "));
    println!("summary table_of_D-90_for_this_machine_only: {}", row(findings));
    if cfg!(not(windows)) {
        println!("summary note=the table is about Windows, this run only tries the program");
    }
    missing.is_empty()
}
