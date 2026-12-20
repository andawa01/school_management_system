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

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.exceptions import AppError
from app.db.seed import seed_identity, seed_notification_templates
from app.services import identity_service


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

    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
