"""Administrative password reset for AgroDecide API v2 (PostgreSQL).

Run from the repository root:
    python -m database.admin.reset_farmer_password --username farmer01
or:
    python -m database.admin.reset_farmer_password --email farmer01@agrodecide.co

The password is read interactively, never accepted as a command-line argument,
and stored only as an Argon2id hash.
"""

import argparse
from getpass import getpass

from argon2 import PasswordHasher, Type

from backend import db


PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128

# Argon2id is explicit. The encoded hash contains its parameters and salt,
# so the existing Argon2 verifier can validate it.
PASSWORD_HASHER = PasswordHasher(type=Type.ID)


def read_new_password() -> str:
    """Read and validate a password without echoing it to the terminal."""
    password = getpass("New password (12-128 characters): ")

    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError(
            f"Password must contain between {PASSWORD_MIN_LENGTH} "
            f"and {PASSWORD_MAX_LENGTH} characters."
        )

    confirmation = getpass("Confirm new password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")

    return password


def reset_password(*, username: str | None = None, email: str | None = None) -> tuple[str, str]:
    """Reset one existing user's password and return (username, email)."""
    if bool(username) == bool(email):
        raise ValueError("Provide exactly one of username or email.")

    new_password = read_new_password()
    password_hash = PASSWORD_HASHER.hash(new_password)

    with db.connect() as conn:
        with conn.cursor() as cur:
            if username:
                cur.execute(
                    """
                    SELECT user_id, username, email
                    FROM iam.users
                    WHERE username = %s
                    FOR UPDATE
                    """,
                    (username,),
                )
            else:
                cur.execute(
                    """
                    SELECT user_id, username, email
                    FROM iam.users
                    WHERE lower(email) = lower(%s)
                    FOR UPDATE
                    """,
                    (email,),
                )

            user = cur.fetchone()
            if user is None:
                raise LookupError("No user was found with that username/email.")

            cur.execute(
                """
                UPDATE iam.users
                SET password_hash = %s,
                    updated_at = now()
                WHERE user_id = %s
                """,
                (password_hash, user[0]),
            )

            if cur.rowcount != 1:
                raise RuntimeError("Password update did not affect exactly one user.")

        # The connection context also commits on successful exit. Commit
        # explicitly here so the success message is printed only after commit.
        conn.commit()

    return user[1], user[2]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reset one AgroDecide farmer password in PostgreSQL."
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--username", help="Exact username, e.g. farmer01")
    target.add_argument("--email", help="Email address of the account")
    args = parser.parse_args()

    try:
        username, email = reset_password(username=args.username, email=args.email)
    except (ValueError, LookupError, RuntimeError) as exc:
        parser.error(str(exc))
    except Exception:
        # Do not print connection details, SQL parameters, or credential data.
        parser.error(
            "Password reset failed. Check the PostgreSQL connection and "
            "database permissions, then try again."
        )

    print(f"Password reset successfully for {username} ({email}).")
    print("The new password was stored as an Argon2id hash.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
