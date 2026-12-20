"""Administration commands.

Usage:
    python -m app.cli seed
    python -m app.cli bootstrap-admin --email admin@example.com
    python -m app.cli create-user --email teacher@example.com --role TEACHER
    python -m app.cli deactivate-user --email teacher@example.com

Omit --password to type the password without echoing it.
"""

import argparse
import asyncio
import getpass
import sys
import uuid

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.exceptions import AppError
from app.db.seed import seed_identity, seed_notification_templates
from app.services import backup_runner, backup_service, identity_service


def _read_password(args: argparse.Namespace) -> str:
    if args.password_stdin:
        password = sys.stdin.readline().strip()
    elif args.password:
        password = args.password
    else:
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Repeat password: "):
            raise AppError("The passwords do not match.")

    if not password:
        raise AppError("A password is required.")

    return password


async def _run_command(db: AsyncSession, args: argparse.Namespace) -> str:
    if args.command == "seed":
        await seed_identity(db)
        await seed_notification_templates(db)
        return "Seed data is in place."

    if args.command == "bootstrap-admin":
        user = await identity_service.bootstrap_school_admin(
            db,
            email=args.email,
            password=_read_password(args),
        )
        return f"Created SCHOOL_ADMIN account {user.email}."

    if args.command == "create-user":
        user = await identity_service.create_user(
            db,
            email=args.email,
            password=_read_password(args),
            role_name=args.role,
        )
        return f"Created {args.role} account {user.email}."

    if args.command == "deactivate-user":
        found = await identity_service.find_user_by_email(db, args.email)
        if found is None:
            raise AppError("The user does not exist.")
        user = await identity_service.deactivate_user(db, found.id)
        return f"Deactivated account {user.email}."

    if args.command == "backup-run":
        backup_record = await backup_runner.run_backup(
            db,
            backup_type=args.backup_type,
        )
        return (
            f"Backup {backup_record.id} completed: "
            f"{backup_record.storage_location} "
            f"({backup_record.file_size} bytes)."
        )

    if args.command == "restore-test":
        restore_record = await backup_runner.restore_test(
            db,
            backup_record_id=args.backup_id,
            tested_by_email=args.tested_by,
            target_database=args.target_database,
            notes=args.notes,
        )
        return f"Restore test {restore_record.id} passed."

    if args.command == "list-backups":
        backups = await backup_service.list_backup_records(db, limit=args.limit)
        backup_lines = [
            f"{row.id}  {row.status}  {row.backup_type}  "
            f"{row.created_at.isoformat()}  {row.storage_location}"
            for row in backups
        ]
        return "\n".join(backup_lines) if backup_lines else "No backup records."

    if args.command == "list-restore-tests":
        restore_tests = await backup_service.list_restore_test_records(
            db,
            limit=args.limit,
        )
        restore_lines = [
            f"{row.id}  {row.status}  {row.created_at.isoformat()}  "
            f"backup={row.backup_record_id}"
            for row in restore_tests
        ]
        return "\n".join(restore_lines) if restore_lines else "No restore test records."

    raise AppError(f"Unknown command: {args.command}")


async def _main(args: argparse.Namespace) -> str:
    # Use a private engine so the command output stays free of SQL echo.
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with session_factory() as db:
            message = await _run_command(db, args)
            await db.commit()
            return message
    finally:
        await engine.dispose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="School Management System administration commands.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("seed", help="Insert roles and permissions.")

    bootstrap = subparsers.add_parser(
        "bootstrap-admin",
        help="Create the initial SCHOOL_ADMIN account. Allowed once.",
    )
    bootstrap.add_argument("--email", required=True)

    create_user = subparsers.add_parser(
        "create-user",
        help="Create a staff account with one role.",
    )
    create_user.add_argument("--email", required=True)
    create_user.add_argument(
        "--role",
        required=True,
        choices=[
            "SCHOOL_ADMIN",
            "HEAD_TEACHER",
            "TEACHER",
            "ACCOUNTANT",
            "RECEPTIONIST",
        ],
    )

    deactivate = subparsers.add_parser(
        "deactivate-user",
        help="Deactivate an account.",
    )
    deactivate.add_argument("--email", required=True)

    backup_run = subparsers.add_parser(
        "backup-run",
        help="Dump PostgreSQL, encrypt it and store a backup record.",
    )
    backup_run.add_argument(
        "--backup-type",
        default="FULL",
        choices=["FULL"],
        help="Backup type. Only FULL is supported.",
    )

    restore_test = subparsers.add_parser(
        "restore-test",
        help="Restore a backup into a temporary database and record the test.",
    )
    restore_test.add_argument("--backup-id", type=uuid.UUID, required=True)
    restore_test.add_argument(
        "--target-database",
        default="school_management_restore_test",
        help="Temporary database name. Must end with _restore_test.",
    )
    restore_test.add_argument("--tested-by", required=True)
    restore_test.add_argument("--notes", default=None)

    list_backups = subparsers.add_parser(
        "list-backups",
        help="List the latest backup records.",
    )
    list_backups.add_argument("--limit", type=int, default=20)

    list_restores = subparsers.add_parser(
        "list-restore-tests",
        help="List the latest restore test records.",
    )
    list_restores.add_argument("--limit", type=int, default=20)

    for command in (bootstrap, create_user):
        command.add_argument(
            "--password",
            help="Password. Omit to type it without echo.",
        )
        command.add_argument(
            "--password-stdin",
            action="store_true",
            help="Read the password from standard input.",
        )

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        message = asyncio.run(_main(args))
    except AppError as exc:
        print(f"Error: {exc.detail}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
