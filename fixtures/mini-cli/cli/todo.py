"""Command-line entry point for the mini-cli todo manager."""
import argparse

from cli.models import Task
from cli.store import load_tasks, save_tasks


def cmd_add(args: argparse.Namespace) -> None:
    tasks = load_tasks()
    next_id = max((t.id for t in tasks), default=0) + 1
    tasks.append(Task(id=next_id, text=args.text))
    save_tasks(tasks)
    print(f"added #{next_id}: {args.text}")


def cmd_list(args: argparse.Namespace) -> None:
    for t in load_tasks():
        mark = "x" if t.done else " "
        print(f"[{mark}] #{t.id} {t.text}")


def cmd_done(args: argparse.Namespace) -> None:
    tasks = load_tasks()
    for t in tasks:
        if t.id == args.id:
            t.done = True
    save_tasks(tasks)
    print(f"done #{args.id}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="todo", description="tiny todo manager")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="add a task")
    p_add.add_argument("text")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="list tasks")
    p_list.set_defaults(func=cmd_list)

    p_done = sub.add_parser("done", help="mark a task done")
    p_done.add_argument("id", type=int)
    p_done.set_defaults(func=cmd_done)

    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
