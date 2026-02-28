#!/usr/bin/env python3
"""
sqlshell.py — Professional interactive SQL Server CLI

Usage:
    python3 sqlshell.py -S <server> -U <user> -P <password> [-d <database>]
    python3 sqlshell.py -S localhost -U SA          # prompts for password

Requirements:
    pip install pymssql

GitHub: https://github.com/abdellahBSK/sqlshell
License: MIT
"""

import sys
import os
import time
import argparse
import getpass
from datetime import datetime

try:
    import pymssql
except ImportError:
    print("❌  pymssql not found. Run: pip3 install pymssql")
    sys.exit(1)

# ─── Optional readline support (history, arrow keys) ────────────────────────
try:
    import readline
    READLINE = True
    HISTORY_FILE = os.path.expanduser("~/.sqlshell_history")
    try:
        readline.read_history_file(HISTORY_FILE)
    except FileNotFoundError:
        pass
    readline.set_history_length(500)
except ImportError:
    READLINE = False

# ─── ANSI colours ────────────────────────────────────────────────────────────
class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"
    GRAY    = "\033[90m"

def c(text, *codes):
    return "".join(codes) + str(text) + C.RESET

# ─── Pretty table printer ─────────────────────────────────────────────────────
def print_table(cols, rows):
    if not rows:
        print(c("  (no rows returned)", C.DIM, C.GRAY))
        return

    # compute column widths
    widths = [len(str(col)) for col in cols]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val) if val is not None else "NULL"))

    sep   = "┼".join("─" * (w + 2) for w in widths)
    top   = "╔" + "╤".join("═" * (w + 2) for w in widths) + "╗"
    mid   = "╟" + sep + "╢"
    bot   = "╚" + "╧".join("═" * (w + 2) for w in widths) + "╝"
    row_f = lambda vals, color="": "║" + "│".join(
        f" {c(str(v) if v is not None else 'NULL', color):<{w+len(color)+len(C.RESET)}} "
        if color else f" {str(v) if v is not None else 'NULL':<{w}} "
        for v, w in zip(vals, widths)
    ) + "║"

    print(c(top, C.BLUE))
    # header
    header = "║" + "│".join(
        f" {c(str(col).upper(), C.BOLD, C.CYAN):<{w + len(C.BOLD) + len(C.CYAN) + len(C.RESET)}} "
        for col, w in zip(cols, widths)
    ) + "║"
    print(header)
    print(c(mid, C.BLUE))

    # rows — alternate shading
    for i, row in enumerate(rows):
        shade = C.DIM if i % 2 == 0 else ""
        cells = "║" + "│".join(
            f" {c(str(v) if v is not None else c('NULL', C.DIM, C.RED), shade):<{w + (len(shade)+len(C.RESET) if shade else 0)}} "
            for v, w in zip(row, widths)
        ) + "║"
        print(cells)

    print(c(bot, C.BLUE))

# ─── Helpers ──────────────────────────────────────────────────────────────────
def elapsed(start):
    ms = (time.time() - start) * 1000
    return f"{ms:.1f}ms" if ms < 1000 else f"{ms/1000:.2f}s"

def current_db(cursor):
    try:
        cursor.execute("SELECT DB_NAME()")
        return cursor.fetchone()[0]
    except Exception:
        return "?"

def print_banner(server, user, db):
    print()
    print(c("  ╔══════════════════════════════════════╗", C.BLUE))
    print(c("  ║  ", C.BLUE) + c("SQL", C.BOLD, C.CYAN) + c("shell", C.BOLD, C.WHITE) +
          c("  —  SQL Server CLI", C.DIM, C.GRAY) + c("         ║", C.BLUE))
    print(c("  ╚══════════════════════════════════════╝", C.BLUE))
    print(f"  {c('Server:', C.GRAY)} {c(server, C.GREEN)}   "
          f"{c('User:', C.GRAY)} {c(user, C.GREEN)}   "
          f"{c('DB:', C.GRAY)} {c(db, C.YELLOW)}")
    print()
    print(c("  Commands: ", C.GRAY) +
          c("\\help", C.CYAN) + c("  \\dbs  \\tables  \\use <db>  \\desc <table>  exit", C.GRAY))
    print()

def print_help():
    cmds = [
        ("\\help",          "Show this help"),
        ("\\dbs",           "List all databases"),
        ("\\tables",        "List tables in current database"),
        ("\\desc <table>",  "Describe a table (columns, types)"),
        ("\\use <db>",      "Switch to a database"),
        ("\\history",       "Show command history"),
        ("\\timing on/off", "Toggle query timing (default: on)"),
        ("go  or  ;",       "Execute the current query buffer"),
        ("exit / quit",     "Exit sqlshell"),
    ]
    print()
    print(c("  ┌─ Built-in Commands ─────────────────────────────┐", C.BLUE))
    for cmd, desc in cmds:
        print(f"  │  {c(f'{cmd:<20}', C.CYAN)}{c(desc, C.GRAY)}")
    print(c("  └────────────────────────────────────────────────┘", C.BLUE))
    print()

# ─── Meta-command handler ─────────────────────────────────────────────────────
def handle_meta(cmd, cursor, conn, state):
    cmd = cmd.strip()
    low = cmd.lower()

    if low in ("\\help", "\\h", "\\?"):
        print_help()

    elif low == "\\dbs":
        cursor.execute("SELECT name, state_desc, create_date FROM sys.databases ORDER BY name")
        print_table(["Database", "State", "Created"], cursor.fetchall())

    elif low == "\\tables":
        cursor.execute("""
            SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
            FROM INFORMATION_SCHEMA.TABLES
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """)
        print_table(["Schema", "Table", "Type"], cursor.fetchall())

    elif low.startswith("\\use "):
        db = cmd[5:].strip()
        try:
            conn.select_db(db)
            state["db"] = db
            print(c(f"  ✔  Switched to database: {db}", C.GREEN))
        except Exception as e:
            print(c(f"  ✖  {e}", C.RED))

    elif low.startswith("\\desc "):
        table = cmd[6:].strip()
        cursor.execute(f"""
            SELECT COLUMN_NAME, DATA_TYPE,
                   CHARACTER_MAXIMUM_LENGTH,
                   IS_NULLABLE, COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = '{table}'
            ORDER BY ORDINAL_POSITION
        """)
        rows = cursor.fetchall()
        if rows:
            print_table(["Column", "Type", "Max Len", "Nullable", "Default"], rows)
        else:
            print(c(f"  ✖  Table '{table}' not found.", C.RED))

    elif low == "\\history":
        if READLINE:
            total = readline.get_current_history_length()
            start = max(1, total - 20)
            print()
            for i in range(start, total + 1):
                print(f"  {c(str(i).rjust(4), C.GRAY)}  {readline.get_history_item(i)}")
            print()
        else:
            print(c("  readline not available.", C.YELLOW))

    elif low.startswith("\\timing"):
        parts = low.split()
        if len(parts) == 2 and parts[1] == "off":
            state["timing"] = False
            print(c("  Timing off.", C.GRAY))
        else:
            state["timing"] = True
            print(c("  Timing on.", C.GRAY))

    else:
        print(c(f"  Unknown command: {cmd}  (try \\help)", C.YELLOW))

# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="sqlshell — Professional interactive SQL Server CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example:\n  python3 sqlshell.py -S localhost -U SA -P mypassword -d mydb"
    )
    parser.add_argument("-S", "--server",   default="localhost", help="SQL Server host (default: localhost)")
    parser.add_argument("-U", "--user",     default="SA",        help="Login username (default: SA)")
    parser.add_argument("-P", "--password", default=None,        help="Login password (prompted if omitted)")
    parser.add_argument("-d", "--database", default="master",    help="Initial database (default: master)")
    args = parser.parse_args()

    # Prompt for password if not provided — never hardcode credentials
    if args.password is None:
        try:
            args.password = getpass.getpass(f"  Password for {args.user}@{args.server}: ")
        except KeyboardInterrupt:
            print()
            sys.exit(0)

    # ── connect ──
    try:
        conn = pymssql.connect(
            server=args.server,
            user=args.user,
            password=args.password,
            database=args.database,
            autocommit=False,
        )
    except Exception as e:
        print(c(f"\n  ✖  Connection failed: {e}\n", C.RED))
        sys.exit(1)

    cursor = conn.cursor()
    state  = {"timing": True, "db": current_db(cursor)}
    print_banner(args.server, args.user, state["db"])

    buffer = []

    try:
        while True:
            # ── prompt ──
            db_label = c(state["db"], C.YELLOW)
            prompt   = (f"{db_label}{c('>', C.GRAY)} " if not buffer
                        else c("  · ", C.DIM, C.GRAY))
            try:
                line = input(prompt)
            except (EOFError, KeyboardInterrupt):
                print()
                break

            stripped = line.strip()

            # exit
            if stripped.lower() in ("exit", "quit", "\\q"):
                break

            # meta-commands
            if stripped.startswith("\\"):
                handle_meta(stripped, cursor, conn, state)
                continue

            # execute triggers: lone 'go' or line ending with ';'
            execute_now = (
                stripped.lower() == "go" or
                stripped.endswith(";")
            )

            if stripped.lower() != "go":
                buffer.append(line)

            if execute_now and buffer:
                query = "\n".join(buffer).rstrip(";").strip()
                buffer = []

                if not query:
                    continue

                # save to readline history as one entry
                if READLINE:
                    readline.add_history(query.replace("\n", " "))

                start = time.time()
                try:
                    cursor.execute(query)

                    if cursor.description:
                        cols = [d[0] for d in cursor.description]
                        rows = cursor.fetchall()
                        print()
                        print_table(cols, rows)
                        count_msg = f"  {len(rows)} row{'s' if len(rows) != 1 else ''}"
                        timing_msg = f"  ({elapsed(start)})" if state["timing"] else ""
                        print(c(count_msg + timing_msg, C.DIM, C.GRAY))
                        print()
                    else:
                        conn.commit()
                        ra = cursor.rowcount
                        timing_msg = f"  ({elapsed(start)})" if state["timing"] else ""
                        print(c(f"\n  ✔  OK — {ra} row{'s' if ra != 1 else ''} affected{timing_msg}\n",
                                C.GREEN))

                except Exception as e:
                    conn.rollback()
                    print(c(f"\n  ✖  {e}\n", C.RED))

    finally:
        if READLINE:
            readline.write_history_file(HISTORY_FILE)
        conn.close()
        print(c("\n  Goodbye.\n", C.DIM, C.GRAY))


if __name__ == "__main__":
    main()
