"""Argument definitions for the `mfactory` command."""

from __future__ import annotations

import argparse

from .. import config

EPILOG = """\
install and maintain
  install | upgrade | uninstall | doctor | status | sync
see the configuration
  config show | graph | models | skills
run jobs (the orchestrator skill uses these)
  queue | create <issue> | next <job> | done <job> | answer <job> <outcome>
  watch [--every SECONDS]   wait until there is work, such as a comment on a waiting job
  file <title>              open an issue in the queue; its text is read from standard input
  close issue <job> | close job <job> [--merged <pr>] | move <job> <step> [note]
  delete <job> [--worktree] [--branch] [--remote] [--pr] [--force]
  tracker show [--json] | tracker sync | tracker suggest [--json]
manage your own issues (no job is started)
  issue list [--tracker T] [--mine] [--json]
  issue show <issue> [--json]
  issue create <title> [--tracker T] [--queue] [--label L] [--assignee A]   text on standard input
  issue comment <issue>     the comment is read from standard input
  issue move <issue> <status> | issue close <issue> [--not-planned]
  issue guide [--json]      the skills and rules to follow when managing issues
plan the queue across jobs
  plan snapshot [--json] [--label NAME]
  plan collect [--json]
  plan scan [--force] | plan due | plan ingest [--reply]
  plan release <ref>
  plan approve <F-n> | plan dismiss <F-n> [reason]
other
  checks | telemetry status | telemetry events | telemetry trace
  telemetry validate | telemetry export | telemetry prune
  dashboard | start dashboard | stop | version
several projects
  workspace add [path] | remove [path] | list | queue | init

A <job> is its id (004-dark-mode), the number in its id (004) or its issue (12 or #12).
`install` is the same command as `init`.
"""


def parser() -> argparse.ArgumentParser:
    command: argparse.ArgumentParser = argparse.ArgumentParser(
        prog="mfactory", description="A software factory for this repository.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub: argparse._SubParsersAction[argparse.ArgumentParser] = command.add_subparsers(
        dest="command", metavar="<command>")

    def install_parser(name: str, help_text: str) -> argparse.ArgumentParser:
        installed: argparse.ArgumentParser = sub.add_parser(name, help=help_text)
        installed.add_argument("--tool", action="append", choices=sorted(config.load_adapters()), metavar="TOOL",
                               help="claude, cursor or codex; repeat for several (default: claude)")
        installed.add_argument("--personal", action="store_true",
                               help="keep factory.toml, .factory/ and the generated files untracked in this checkout")
        return installed

    install_parser("install", "install the factory into this repository")
    install_parser("init", "install the factory into this repository")
    sync: argparse.ArgumentParser = sub.add_parser("sync", help="write the agent and skill files from factory.toml")
    sync.add_argument("--check", action="store_true", help="change nothing; exit 1 if anything is out of date")
    doctor: argparse.ArgumentParser = sub.add_parser("doctor", help="check that everything a run needs is in place")
    doctor.add_argument("--skip-checks", action="store_true",
                        help="accepted and ignored; doctor does not run [checks].commands")
    upgrade: argparse.ArgumentParser = sub.add_parser(
        "upgrade", help="upgrade the global CLI and every installed project")
    upgrade.add_argument("--version", default="latest", dest="ref",
                         help="a release tag such as v0.2.0 (default: latest)")
    upgrade.add_argument("--source", help="a local copy of the factory to install from, instead of downloading")
    upgrade.add_argument("--self", action="store_true", help="update only the global CLI")
    upgrade.add_argument("--all", action="store_true", help="upgrade only the projects in the workspace")
    upgrade.add_argument("--dry-run", action="store_true", help="print the plan and change nothing")
    remove: argparse.ArgumentParser = sub.add_parser("uninstall", help="remove the factory from this repository")
    remove.add_argument("--config", action="store_true", help="also delete factory.toml")
    remove.add_argument("--labels", action="store_true", help="also delete the factory labels on GitHub")
    status: argparse.ArgumentParser = sub.add_parser(
        "status", help="show the installed version and whether generated files are current")
    status.add_argument("--all", action="store_true", help="one row per project in the workspace")

    show: argparse.ArgumentParser = sub.add_parser("config", help="show the merged configuration")
    show.add_argument("action", choices=["show"])
    show.add_argument("--json", action="store_true")
    graph: argparse.ArgumentParser = sub.add_parser("graph", help="show a pipe in effect")
    graph.add_argument("--json", action="store_true")
    graph.add_argument("--pipe", "--pipeline", dest="pipe", metavar="NAME", help="the pipe to show; default: default")
    # `pipelines` is the name this command had before it was released as `pipes`.
    pipes: argparse.ArgumentParser = sub.add_parser("pipes", aliases=["pipelines"],
                                                    help="list, show or validate the YAML pipes in factory/pipes/")
    pipes_sub = pipes.add_subparsers(dest="pipes_what", required=True)
    pipes_list: argparse.ArgumentParser = pipes_sub.add_parser("list", help="every pipe, its file and steps")
    pipes_list.add_argument("--json", action="store_true",
                            help="one JSON object: the pipes, [run].pipe, and whether to ask which to use")
    pipes_show: argparse.ArgumentParser = pipes_sub.add_parser("show", help="one pipe after extends, as YAML")
    pipes_show.add_argument("name")
    pipes_sub.add_parser("validate", help="check every pipe file against the schema and the graph rules")
    pipes_sub.add_parser("schema", help="print the JSON Schema of a pipe file")
    migrate: argparse.ArgumentParser = sub.add_parser("migrate", help="move old settings to their new home")
    migrate.add_argument("what", choices=["layout", "pipes"],
                         help="layout: factory.toml at the root into factory/; "
                              "pipes: [steps.*] in factory.toml to factory/pipes/default.yaml")
    sub.add_parser("models", help="show the model and effort of each agent, per tool")
    sub.add_parser("skills", help="list skills and instruction files, and which agents read them")

    queue_run: argparse.ArgumentParser = sub.add_parser("queue", help="what to run now")
    queue_run.add_argument("--json", action="store_true",
                           help="one JSON array, with each issue's title, URL, dates, author and labels")
    watch: argparse.ArgumentParser = sub.add_parser(
        "watch", help="wait until there is work, such as a comment on a waiting job, then print it like queue")
    watch.add_argument("--every", type=float, default=60, metavar="SECONDS",
                       help="seconds between checks (default 60, at least 15)")
    create: argparse.ArgumentParser = sub.add_parser("create", help="start a job for a labeled issue")
    create.add_argument("issue")
    create.add_argument("--pipe", "--pipeline", dest="pipe", metavar="NAME",
                        help="the pipe the job runs; default: [run].pipe, or the only pipe")
    file: argparse.ArgumentParser = sub.add_parser(
        "file", help="open an issue in the queue; its text is read from standard input")
    file.add_argument("--tracker", choices=config.TRACKER_KINDS,
                      help="with two trackers, where to open it; the first in [tracker].kind otherwise")
    file.add_argument("title", nargs="+")
    nxt: argparse.ArgumentParser = sub.add_parser("next", help="say what the orchestrator must do for a job")
    nxt.add_argument("job")
    done: argparse.ArgumentParser = sub.add_parser("done", help="read the outcome of the step an agent finished")
    done.add_argument("job")
    done.add_argument("--reply", action="store_true", help="read the agent's reply from standard input")
    answer: argparse.ArgumentParser = sub.add_parser("answer", help="reply to a step that waits for a person")
    answer.add_argument("job")
    answer.add_argument("outcome", help="approve, changes, feedback, answer or reject, as the step allows")
    answer.add_argument("text", nargs="*", help="your words; or pass them on standard input")
    close: argparse.ArgumentParser = sub.add_parser("close", help="close a job's issue, or end a job, by hand")
    close_sub: argparse._SubParsersAction[argparse.ArgumentParser] = close.add_subparsers(
        dest="close_what", required=True, metavar="<issue|job>")
    close_issue: argparse.ArgumentParser = close_sub.add_parser(
        "issue", help="close the job's issue on GitHub; the job is not touched")
    close_issue.add_argument("job")
    close_issue.add_argument("--not-planned", action="store_true", help="close as not planned, not completed")
    close_job: argparse.ArgumentParser = close_sub.add_parser(
        "job", help="end the job as done from any step; the issue stays open")
    close_job.add_argument("job")
    close_job.add_argument("--merged", metavar="PR", type=int,
                           help="the pull request that merged this work, if not the job's own; recorded on the job")
    move: argparse.ArgumentParser = sub.add_parser(
        "move", help="put an unfinished job at any enabled step, outside the graph's edges")
    move.add_argument("job")
    move.add_argument("step", help="the step to put the job at, as factory.toml names it")
    move.add_argument("text", nargs="*", help="a note for the next agent; or pass it on standard input")
    route: argparse.ArgumentParser = sub.add_parser("route", help="show which agents a job uses")
    route.add_argument("job")
    delete: argparse.ArgumentParser = sub.add_parser(
        "delete", help="remove a job folder and rewrite the dashboard index")
    delete.add_argument("job")
    delete.add_argument("--worktree", action="store_true", help="remove the job's worktrees")
    delete.add_argument("--branch", action="store_true",
                        help="delete the local branch; also removes the worktree")
    delete.add_argument("--remote", action="store_true", help="delete the branch on origin")
    delete.add_argument("--pr", action="store_true", help="close the job's open pull request")
    delete.add_argument("--force", action="store_true",
                        help="worktree, local branch, remote branch, and the open pull request")

    issue: argparse.ArgumentParser = sub.add_parser(
        "issue", help="list, show, create, comment on, move or close issues; never starts a job")
    issue_sub: argparse._SubParsersAction[argparse.ArgumentParser] = issue.add_subparsers(
        dest="issue_what", required=True, metavar="<list|show|create|comment|move|close|guide>")
    issue_list: argparse.ArgumentParser = issue_sub.add_parser(
        "list", help="open issues, and a Jira board's cards that are not done, in or out of the queue")
    issue_list.add_argument("--tracker", choices=config.TRACKER_KINDS, help="only this tracker")
    issue_list.add_argument("--mine", action="store_true", help="only the issues assigned to you")
    issue_list.add_argument("--json", action="store_true", help="the list as one JSON object")
    issue_show: argparse.ArgumentParser = issue_sub.add_parser(
        "show", help="one issue: its text, comments, job, and the statuses it can move to")
    issue_show.add_argument("issue", help="a number such as 12, or a Jira key such as PROJ-7")
    issue_show.add_argument("--json", action="store_true", help="the issue as one JSON object")
    issue_create: argparse.ArgumentParser = issue_sub.add_parser(
        "create", help="open an issue; its text is read from standard input. Not queued unless --queue")
    issue_create.add_argument("--tracker", choices=config.TRACKER_KINDS,
                              help="with two trackers, where to open it; the first in [tracker].kind otherwise")
    issue_create.add_argument("--queue", action="store_true", help="also put it in the factory's queue, as `file` does")
    issue_create.add_argument("--label", action="append", default=[],
                              help="a label, added to [issues].labels; repeatable. Not created when missing")
    issue_create.add_argument("--assignee", action="append", default=[],
                              help='a login, or a Jira account id, added to [issues].assignees; "@me" is you')
    issue_create.add_argument("title", nargs="+")
    issue_comment: argparse.ArgumentParser = issue_sub.add_parser(
        "comment", help="post your comment on an issue; its text is read from standard input")
    issue_comment.add_argument("issue")
    issue_comment.add_argument("text", nargs="*", help="your words; or pass them on standard input")
    issue_move: argparse.ArgumentParser = issue_sub.add_parser(
        "move", help="move a Jira card with no running job to a status; `move <job> <step>` moves a job")
    issue_move.add_argument("issue")
    issue_move.add_argument("status", nargs="+", help="the status as the board names it, such as In Progress")
    issue_close: argparse.ArgumentParser = issue_sub.add_parser(
        "close", help="close an issue; one with a job is closed through the job")
    issue_close.add_argument("issue")
    issue_close.add_argument("--not-planned", action="store_true", help="close as not planned, not completed")
    issue_guide: argparse.ArgumentParser = issue_sub.add_parser(
        "guide", help="the skills and instruction files to follow when managing issues: [skills|rules].issues")
    issue_guide.add_argument("--json", action="store_true", help="the list as one JSON object")

    tracker: argparse.ArgumentParser = sub.add_parser(
        "tracker", help="the steps against the tracker's board, and cards put back in place")
    tracker_sub: argparse._SubParsersAction[argparse.ArgumentParser] = tracker.add_subparsers(
        dest="tracker_what", required=True, metavar="<show|sync|suggest>")
    tracker_show: argparse.ArgumentParser = tracker_sub.add_parser(
        "show", help="each step's status and board column, and what is wrong with them")
    tracker_show.add_argument("--json", action="store_true", help="the report as one JSON object")
    tracker_sub.add_parser("sync", help="move every unfinished job's card to its step's status")
    tracker_suggest: argparse.ArgumentParser = tracker_sub.add_parser(
        "suggest", help="the Jira board that works well for this pipeline, and its [tracker.jira.columns]")
    tracker_suggest.add_argument("--json", action="store_true", help="the suggestion as one JSON object")

    plan: argparse.ArgumentParser = sub.add_parser(
        "plan", help="the planner: duplicates, dependencies and priority across the queue")
    plan_sub: argparse._SubParsersAction[argparse.ArgumentParser] = plan.add_subparsers(
        dest="plan_what", required=True,
        metavar="<snapshot|collect|scan|due|summary|show|suggest|ingest|release|approve|dismiss|apply>")
    plan_snapshot: argparse.ArgumentParser = plan_sub.add_parser(
        "snapshot", help="every queued issue and job of this project, as tickets")
    plan_snapshot.add_argument("--json", action="store_true", help="the snapshot as one JSON object")
    plan_snapshot.add_argument("--label", help="the project's name in refs; the repository's folder by default")
    plan_collect: argparse.ArgumentParser = plan_sub.add_parser(
        "collect", help="every project of the workspace as one snapshot, with candidate pairs")
    plan_collect.add_argument("--json", action="store_true", help="the snapshot as one JSON object")
    plan_scan: argparse.ArgumentParser = plan_sub.add_parser(
        "scan", help="collect, then say whether the scan agent should run")
    plan_scan.add_argument("--force", action="store_true", help="scan even if nothing changed or it is not time")
    plan_sub.add_parser("due", help="print scan or not due")
    plan_summary: argparse.ArgumentParser = plan_sub.add_parser(
        "summary", help="what needs attention, what is held, the pipeline and the last scan")
    plan_summary.add_argument("--fresh", action="store_true",
                              help="when tickets changed since the last scan, print the scan agent's start lines")
    plan_summary.add_argument("--project", help="only this project, as named in refs")
    plan_summary.add_argument("--json", action="store_true", help="the report as one JSON object")
    plan_show: argparse.ArgumentParser = plan_sub.add_parser("show", help="the findings and their status")
    plan_show.add_argument("--json", action="store_true", help="the findings file as one JSON object")
    plan_sub.add_parser(
        "suggest", help='add one finding from standard input: {"findings": [one entry]}, checked like ingest')
    plan_ingest: argparse.ArgumentParser = plan_sub.add_parser(
        "ingest", help="check the scan agent's draft and merge it into the findings")
    plan_ingest.add_argument("--reply", action="store_true", help="read the draft from standard input")
    plan_release: argparse.ArgumentParser = plan_sub.add_parser(
        "release", help="run a held job or issue now, without waiting for the job it waits on")
    plan_release.add_argument("ref", help="a job id, or an issue key such as 12, #12 or PROJ-7")
    plan_approve: argparse.ArgumentParser = plan_sub.add_parser(
        "approve", help="carry out the action of an open finding, in the project that owns its first ticket")
    plan_approve.add_argument("finding", help="a finding's id, such as F-3")
    plan_dismiss: argparse.ArgumentParser = plan_sub.add_parser(
        "dismiss", help="drop a finding until one of its tickets changes")
    plan_dismiss.add_argument("finding", help="a finding's id, such as F-3")
    plan_dismiss.add_argument("reason", nargs="*", help="why, for the record")
    plan_apply: argparse.ArgumentParser = plan_sub.add_parser(
        "apply", help="carry out one planner action in this project (`plan approve` runs this)")
    plan_apply.add_argument("--action", required=True, help="the action, as a JSON object")
    plan_apply.add_argument(
        "--refs", required=True, help='{"<ref>": {"project": <path>, "key": <key>, "url": <url>}} per ref it names')

    checks_parser: argparse.ArgumentParser = sub.add_parser(
        "checks", help="run [checks].commands in the current directory, or in DIR with -C")
    checks_parser.add_argument(
        "-C", "--directory", metavar="DIR", default=None,
        help="run in DIR instead of the current directory, so an agent need not `cd` first")
    telemetry: argparse.ArgumentParser = sub.add_parser(
        "telemetry", help="local execution records: status, events, trace, export, validate, prune")
    telemetry_sub: argparse._SubParsersAction[argparse.ArgumentParser] = telemetry.add_subparsers(
        dest="telemetry_what", required=True, metavar="<command>")
    telemetry_sub.add_parser("status", help="collection health and how much data is on disk")
    events: argparse.ArgumentParser = telemetry_sub.add_parser("events", help="print events for one job")
    events.add_argument("job", help="job id, its number, or its issue")
    events.add_argument("--type", dest="event_type", help="only this event type")
    trace: argparse.ArgumentParser = telemetry_sub.add_parser(
        "trace", help="print one job as a tree of steps, outcomes, and agent actions")
    trace.add_argument("job", help="job id, its number, or its issue")
    telemetry_sub.add_parser("validate", help="report malformed records and schema problems")
    export: argparse.ArgumentParser = telemetry_sub.add_parser("export", help="write telemetry as JSONL or CSV")
    export.add_argument("--format", choices=("jsonl", "csv"), default="jsonl")
    export.add_argument("--type", dest="event_type", help="only this event type")
    export.add_argument("--job", help="one job; omit for every job")
    export.add_argument("--output", help="file to write; default is standard output")
    prune: argparse.ArgumentParser = telemetry_sub.add_parser(
        "prune", help="drop telemetry older than retention_days; active jobs are kept")
    prune.add_argument("--dry-run", action="store_true", help="say what would be removed")
    sub.add_parser("hook")  # no help text: argparse then leaves it out of the list
    line: argparse.ArgumentParser = sub.add_parser("statusline")  # Claude Code's status line runs this
    line.add_argument("--then", help="the status line command to run after recording")
    def dashboard_flags(target: argparse.ArgumentParser) -> None:
        target.add_argument("--port", type=int, default=4747)
        target.add_argument("--no-open", action="store_true", help="don't open a browser")

    board: argparse.ArgumentParser = sub.add_parser(
        "dashboard", help="serve the read-only dashboard for every project in the workspace")
    dashboard_flags(board)
    start: argparse.ArgumentParser = sub.add_parser("start", help="start a service in the background")
    start_sub: argparse._SubParsersAction[argparse.ArgumentParser] = start.add_subparsers(
        dest="service", required=True, metavar="<service>")
    start_board: argparse.ArgumentParser = start_sub.add_parser(
        "dashboard", help="serve the dashboard and return")
    dashboard_flags(start_board)
    stop: argparse.ArgumentParser = sub.add_parser("stop", help="stop the background dashboard")
    stop.add_argument("service", nargs="?", choices=["dashboard"], default="dashboard")
    workspace: argparse.ArgumentParser = sub.add_parser(
        "workspace", help="the projects this machine's dashboard and queue cover")
    workspace_sub: argparse._SubParsersAction[argparse.ArgumentParser] = workspace.add_subparsers(
        dest="workspace_command", required=False, metavar="<command>")
    workspace_sub.add_parser("init", help="write workspace.toml in the current directory")
    add: argparse.ArgumentParser = workspace_sub.add_parser(
        "add", help="add this repository, or a path, to the workspace")
    add.add_argument("path", nargs="?")
    drop: argparse.ArgumentParser = workspace_sub.add_parser(
        "remove", help="remove this repository, or a project by its path or folder name")
    drop.add_argument("path", nargs="?")
    workspace_sub.add_parser("list", help="list the projects in workspace.toml")
    queue: argparse.ArgumentParser = workspace_sub.add_parser("queue", help="run each project's own factory queue")
    queue.add_argument("--concurrency", type=int, metavar="N",
                       help="cap for new and resume rows across projects (default: [workspace].concurrency)")
    sub.add_parser("version", help="print the factory's version")
    return command
