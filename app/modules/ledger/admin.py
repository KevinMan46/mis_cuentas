import argparse
import asyncio
import sys
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.database import create_engine, create_sessions
from app.core.errors import AppError
from app.core.loops import event_loop
from app.modules.ledger.auth import LocalAuth
from app.modules.ledger.schemas import Login


async def provision(settings: Settings, data: Login, *, reset: bool) -> None:
    engine = create_engine(settings, administrative=True)
    try:
        await LocalAuth(create_sessions(engine)).provision(data, reset=reset)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Set up the local ledger administrator"
    )
    parser.add_argument("username")
    parser.add_argument(
        "--reset", action="store_true", help="Replace the password and revoke sessions"
    )
    args = parser.parse_args()
    try:
        settings = Settings()
        _ = settings.administrative_url
    except ValueError:
        parser.error("Configure APP_ENV and PostgreSQL URLs in .env.")
    if not settings.is_ledger:
        parser.error("Select APP_PROFILE=ledger.")
    try:
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            password = getpass("Password (12-128 characters): ")
            if password != getpass("Confirm password: "):
                parser.error("Passwords do not match.")
        data = Login(username=args.username, password=SecretStr(password))
    except ValidationError:
        parser.error(
            "Use 1-64 letters, digits, dots, hyphens or underscores for the username and 12-128 characters for the password."
        )
    except GetPassWarning, EOFError:
        parser.error("Run this command in an interactive terminal.")
    try:
        asyncio.run(
            provision(settings, data, reset=args.reset), loop_factory=event_loop
        )
    except AppError as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from None
    print("Administrator password reset." if args.reset else "Administrator created.")


if __name__ == "__main__":
    main()
