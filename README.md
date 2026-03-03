# ⏱ clockin

> Clock in when you start. Clock out when you stop.

**clockin** is a simple, colorful CLI time tracker for Linux. No accounts, no cloud, no bloat — just your terminal and your time. Track sessions, tag your work, view weekly and monthly summaries, and export to CSV.

[![Get it from the Snap Store](https://snapcraft.io/static/images/badges/en/snap-store-black.svg)](https://snapcraft.io/clockin)

---

## Installation

### Via Snap (recommended)
```bash
sudo snap install clockin
```

### Manual (no install)
```bash
git clone git@github.com:anuragbhattacharjee/clockin.git
cd clockin
chmod +x clockin.py
./clockin.py start "My first session"
```

Optionally alias it globally:
```bash
echo 'alias clockin="~/clockin/clockin.py"' >> ~/.bashrc
source ~/.bashrc
```

---

## Usage

### Start a timer
```bash
clockin start "Fix ZTP migration bug"
clockin start "Code review" --tag work
clockin start "Deep work session" --tag work,urgent
```

The timer runs live in your terminal:
```
  ⏱  Fix ZTP migration bug — 00:12:34
```
Press **Ctrl+C** to stop and save the session.

### Stop a running timer
```bash
clockin stop
```

Prints a session report:
```
────────────────────────────────────────────────────────
  Session Report
────────────────────────────────────────────────────────
  Task     : Fix ZTP migration bug
  Tags     : #work #urgent
  Started  : 2026-03-03 10:15:00
  Ended    : 2026-03-03 11:03:42
  Duration : 48m 42s
────────────────────────────────────────────────────────
  Sessions today : 3
  Total today    : 2h 14m
────────────────────────────────────────────────────────
```

### Check elapsed time
```bash
clockin status
```

### View session history
```bash
clockin log              # last 10 sessions
clockin log -n 20        # last 20 sessions
clockin log --tag work   # filter by tag
```

### Delete a session
```bash
clockin delete 4         # delete session with ID 4
```
Session IDs are shown in `clockin log`.

### Export to CSV
```bash
clockin export                          # exports to ~/.clockin/
clockin export --out ~/reports/may.csv  # custom path
clockin export --tag work               # filter by tag
```

CSV columns: `id, title, tags, started_at, ended_at, duration_seconds, duration`

### Weekly summary
```bash
clockin summary week
clockin summary week --tag work
```
```
────────────────────────────────────────────────────────
  Week of Mar 03, 2026 Summary
────────────────────────────────────────────────────────
  Sessions : 12
  Total    : 9h 42m

  Daily Breakdown
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
  Mon Mar 02  ████████████░░░░░░░░    2h 10m
  Tue Mar 03  ████████████████████    3h 04m

  Top Tasks
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
  Fix ZTP migration bug          2h 10m  ████ 22%
  Code review                    1h 44m  ███  17%
────────────────────────────────────────────────────────
```

### Monthly summary
```bash
clockin summary month
clockin summary month --tag dev
```

---

## Background Usage

clockin runs in the foreground by default. Use standard Linux tools to send it to the background:

```bash
# Option 1 — nohup
nohup clockin start "Long task" &

# Option 2 — disown
clockin start "Long task" & disown

# Option 3 — systemd-run
systemd-run --user clockin start "Long task"
```

Check progress from another terminal:
```bash
clockin status
```

Stop from another terminal:
```bash
clockin stop
```

---

## Data

All sessions are stored locally in `~/.clockin/sessions.json` — plain JSON, no cloud, no telemetry. Back it up anytime:

```bash
cp ~/.clockin/sessions.json ~/backup/clockin_backup.json
```

---

## Requirements

- Python 3.6+ (stdlib only, no pip installs)
- Linux (Ubuntu 20.04+, 22.04, 24.04 tested)

---

## License

MIT © [Anurag Bhattacharjee](https://github.com/anuragbhattacharjee)
