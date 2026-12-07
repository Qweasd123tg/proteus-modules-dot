
use anyhow::Result;
use clap::{Parser, ValueEnum};
use std::path::PathBuf;
type SessionId = uuid::Uuid;
enum CliCommand { ServerHttp(()), Other }
fn parse_cli_command(task: &[String]) -> Result<CliCommand> {
    Ok(if task == ["server", "http"] { CliCommand::ServerHttp(()) } else { CliCommand::Other })
}
#[derive(Debug, Parser)]
#[command(
    name = "proteus",
    author,
    version,
    long_version = concat!(env!("CARGO_PKG_VERSION"), " (", env!("PROTEUS_BUILD_COMMIT"), ")"),
    about = "CLI-first Proteus skeleton"
)]
struct Cli {
    #[arg(long)]
    config: Option<PathBuf>,
    #[arg(long)]
    cwd: Option<PathBuf>,
    #[arg(long)]
    resume_session: Option<PathBuf>,
    /// Require the existing session at --resume-session to have this ID (server http only).
    #[arg(long, requires = "resume_session", conflicts_with_all = ["new_session", "interactive"])]
    expect_session_id: Option<SessionId>,
    /// Open one confirmed transferred chat without starting a writer (server http only).
    #[cfg(all(target_os = "linux", feature = "private-pinned-installed-reader"))]
    #[arg(
        long,
        requires = "expect_session_id",
        conflicts_with_all = ["plan", "auto_mode", "permission_mode"]
    )]
    read_confirmed_only: bool,
    /// Continue one confirmed transferred chat for one text turn (server http only).
    #[cfg(all(target_os = "linux", feature = "private-pinned-installed-writer"))]
    #[arg(
        long,
        requires = "expect_session_id",
        conflicts_with_all = ["plan", "auto_mode", "permission_mode"]
    )]
    #[cfg_attr(
        all(target_os = "linux", feature = "private-pinned-installed-reader"),
        arg(conflicts_with = "read_confirmed_only")
    )]
    continue_confirmed_text: bool,
    /// Всегда стартовать свежую session вместо resume последней workspace
    /// session (используется subagent process runner-ом для детей).
    #[arg(long)]
    new_session: bool,
    /// Durable immediate parent; only valid for a fresh process subagent.
    #[arg(long, requires = "new_session", conflicts_with = "resume_session")]
    parent_session_id: Option<SessionId>,
    #[arg(short, long)]
    interactive: bool,
    #[arg(long)]
    plan: bool,
    #[arg(long = "auto")]
    auto_mode: bool,
    #[arg(long, value_enum)]
    permission_mode: Option<CliPermissionMode>,
    #[arg(trailing_var_arg = true)]
    task: Vec<String>,
}

#[derive(Debug, Clone, Copy, ValueEnum)]
enum CliPermissionMode {
    Plan,
    Normal,
    #[value(name = "full_access")]
    FullAccess,
    Auto,
}

fn take_expected_http_resume(
    resume_session: &mut Option<PathBuf>,
    expected_session_id: Option<SessionId>,
    command: &CliCommand,
) -> Result<Option<(PathBuf, SessionId)>> {
    let Some(id) = expected_session_id else {
        return Ok(None);
    };
    anyhow::ensure!(
        matches!(command, CliCommand::ServerHttp(_)),
        "--expect-session-id is only valid with server http"
    );
    anyhow::ensure!(!id.is_nil(), "--expect-session-id cannot be nil");
    let path = resume_session
        .take()
        .ok_or_else(|| anyhow::anyhow!("--expect-session-id requires --resume-session"))?;
    Ok(Some((path, id)))
}

#[cfg(all(test, target_os = "linux", feature = "private-pinned-installed-writer"))]
mod pinned_text_writer_cli_tests {
    use super::*;

    #[test]
    fn continuation_requires_exact_intent_and_does_not_enable_other_modes() {
        let base = [
            "proteus",
            "--resume-session",
            "/saved/0000000001",
            "--expect-session-id",
            "00000000-0000-0000-0000-000000000001",
        ];
        const CONTINUE: &str = "--continue-confirmed-text";
        let regular = Cli::try_parse_from(base.into_iter().chain(["server", "http"])).unwrap();
        assert!(!regular.continue_confirmed_text);
        let mut chosen =
            Cli::try_parse_from(base.into_iter().chain([CONTINUE, "server", "http"])).unwrap();
        assert!(chosen.continue_confirmed_text);
        let http = parse_cli_command(&chosen.task).unwrap();
        assert!(
            take_expected_http_resume(&mut chosen.resume_session, chosen.expect_session_id, &http)
                .unwrap()
                .is_some()
        );
        assert!(Cli::try_parse_from(["proteus", CONTINUE, "server", "http"]).is_err());
        assert!(
            Cli::try_parse_from(
                base.into_iter()
                    .chain([CONTINUE, "--auto", "server", "http"])
            )
            .is_err()
        );
        #[cfg(feature = "private-pinned-installed-reader")]
        assert!(
            Cli::try_parse_from(base.into_iter().chain([
                CONTINUE,
                "--read-confirmed-only",
                "server",
                "http",
            ]))
            .is_err()
        );
    }
}
