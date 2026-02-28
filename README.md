# sqlshell 🐚

A professional, colorful interactive SQL Server CLI written in Python — a lightweight alternative to `sqlcmd` that works anywhere Python runs.

```
  ╔══════════════════════════════════════╗
  ║  SQLshell  —  SQL Server CLI         ║
  ╚══════════════════════════════════════╝
  Server: localhost   User: SA   DB: master

  Commands: \help  \dbs  \tables  \use <db>  \desc <table>  exit
```

## Features

- **Colored box-drawing tables** with alternating row shading and bold headers
- **Database name in the prompt** — always know where you are (`master> `)
- **Built-in meta-commands** for common tasks without writing SQL
- **Query timing** — every result shows execution time
- **Arrow keys + persistent history** via readline (`~/.sqlshell_history`)
- **Semicolon or `go`** to execute — works like T-SQL conventions
- **Secure password prompt** — never hardcode credentials

## Requirements

```bash
pip install pymssql
```

> **Note:** `mssql-tools` / `sqlcmd` is not required. This tool connects directly via the `pymssql` driver.

## Usage

```bash
# Basic — will prompt for password
python3 sqlshell.py -S localhost -U SA

# Full options
python3 sqlshell.py -S localhost -U SA -P yourpassword -d mydb

# Optional alias
echo "alias sqlshell='python3 ~/sqlshell.py'" >> ~/.bashrc
source ~/.bashrc
sqlshell -S localhost -U SA
```

## Meta-commands

| Command           | Description                          |
|-------------------|--------------------------------------|
| `\help`           | Show help                            |
| `\dbs`            | List all databases                   |
| `\tables`         | List tables in current database      |
| `\desc <table>`   | Describe a table (columns & types)   |
| `\use <db>`       | Switch to a database                 |
| `\history`        | Show last 20 commands                |
| `\timing on/off`  | Toggle query timing                  |
| `go` or `;`       | Execute the current query buffer     |
| `exit` / `quit`   | Exit sqlshell                        |

## Example Session

```
master> \use AdventureWorks
  ✔  Switched to database: AdventureWorks

AdventureWorks> SELECT TOP 5 FirstName, LastName FROM Person.Person;

╔═══════════╤══════════╗
║ FIRSTNAME │ LASTNAME ║
╟───────────┼──────────╢
  John      │ Smith
  Jane      │ Doe
  ...
╚═══════════╧══════════╝
  5 rows  (12.4ms)
```

## Tested On

- Fedora 43 + SQL Server 2022 (Developer Edition)
- Python 3.10+

## License

MIT
