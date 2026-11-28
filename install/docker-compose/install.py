#!/usr/bin/env python3
"""Prepare a private runtime directory and invoke the documented Compose steps."""

import argparse
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def prepare(directory, email, project):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
        raise ValueError(
            "Project must contain lowercase letters, numbers, underscores or hyphens"
        )
    if not re.fullmatch(r"[A-Za-z0-9_.+%-]+@[A-Za-z0-9.-]+", email):
        raise ValueError(
            "Supply a plain administrator email (letters, numbers and standard address punctuation)"
        )
    directory = Path(directory).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError(
            "Runtime directory must be empty; existing environments are never overwritten"
        )
    text = (HERE / "env.example").read_text()
    values = {"COMPOSE_PROJECT_NAME": project, "PLATFORM_ADMIN_EMAIL": email}
    for key in (
        "PLATFORM_ADMIN_PASSWORD",
        "JWT_SECRET_KEY",
        "AUTH_ENCRYPTION_SECRET",
        "DEFAULT_USER_PASSWORD",
    ):
        values[key] = "Aa1!" + secrets.token_hex(32)
    for key, value in values.items():
        text, count = re.subn(
            r"^" + key + r"=.*$", lambda _: key + "=" + value, text, flags=re.M
        )
        if count != 1:
            raise ValueError("Template must define exactly one " + key)
    fd = os.open(str(directory / ".env"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    shutil.copyfile(HERE / "compose.yaml", directory / "compose.yaml")
    print("Prepared runtime directory: " + str(directory))
    print("Review .env locally before starting; secrets were not printed.")


def compose(directory, *args):
    directory = Path(directory).expanduser().resolve()
    if not (directory / ".env").is_file() or not (directory / "compose.yaml").is_file():
        raise ValueError("Run prepare first or choose an existing runtime directory")
    subprocess.run(
        [
            "docker",
            "compose",
            "--project-directory",
            str(directory),
            "-f",
            str(directory / "compose.yaml"),
            *args,
        ],
        check=True,
    )


def start(directory):
    compose(directory, "config", "--quiet")
    compose(directory, "pull")
    # Only changes the mount root's owner, not existing database files.
    compose(
        directory,
        "run",
        "--pull",
        "never",
        "--rm",
        "--no-deps",
        "--user",
        "0:0",
        "--cap-add",
        "CHOWN",
        "--entrypoint",
        "python3",
        "contextforge",
        "-c",
        'import os; os.chown("/data", 10001, 10001)',
    )
    compose(directory, "up", "-d", "--wait", "--wait-timeout", "240")
    compose(directory, "ps")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "up", "status", "stop"])
    parser.add_argument(
        "--dir", required=True, help="Runtime directory, separate from repository"
    )
    parser.add_argument("--email", help="Required for prepare")
    parser.add_argument(
        "--project", default="contextforge", help="Compose project; unique per instance"
    )
    args = parser.parse_args(argv)
    try:
        if args.action == "prepare":
            if not args.email:
                parser.error("prepare requires --email")
            prepare(args.dir, args.email, args.project)
        elif args.action == "up":
            start(args.dir)
        elif args.action == "status":
            compose(args.dir, "ps")
        else:
            compose(args.dir, "stop")
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
