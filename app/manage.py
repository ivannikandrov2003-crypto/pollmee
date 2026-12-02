"""Local platform administration: python -m app.manage create-admin."""

import argparse
import getpass

from app.application.accounts import Accounts
from app.core.config import Settings
from app.integrations.storage.database import Database


def main() -> None:
    parser = argparse.ArgumentParser(description="Pollmee: локальное администрирование")
    parser.add_argument("command", choices=["create-admin", "migrate", "backup"])
    parser.add_argument("--output", help="Путь к резервной копии SQLite")
    args = parser.parse_args()
    settings = Settings()
    database = Database(settings.database_path)
    if args.command == "backup":
        import sqlite3
        from pathlib import Path

        if not database.path.is_file():
            parser.error("Исходная база данных ещё не создана.")
        if not args.output or Path(args.output).exists():
            parser.error("Укажите --output с новым именем файла.")
        with database.connect() as source, sqlite3.connect(args.output) as target:
            source.backup(target)
        print("Резервная копия создана.")
        return
    database.migrate()
    if args.command == "migrate":
        print("Миграции SQLite применены; старые исследования сохранены.")
        return
    username = input("Логин администратора: ").strip()
    password = getpass.getpass("Пароль (от 8 символов): ")
    if password != getpass.getpass("Повторите пароль: "):
        parser.error("Пароли не совпадают.")
    recovery = Accounts(database).create_admin(username, password)
    print("Администратор создан. Сохраните личный код восстановления:")
    print(recovery)


if __name__ == "__main__":
    main()
