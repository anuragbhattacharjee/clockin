#!/usr/bin/env python3
"""
clockin — A simple CLI timer with session history and reports.

Usage:
  clockin start "Task title"                     # foreground with live output
  clockin start "Task" --tag work,urgent         # with tags
  clockin stop                                   # stop + show report
  clockin status                                 # check elapsed
  clockin log                                    # recent sessions
  clockin log --date today                       # today's sessions
  clockin log --date yesterday                   # yesterday's sessions
  clockin log --date 2026-03-05                  # specific date
  clockin log --tag work                         # filter by tag
  clockin delete <session_id>                    # delete a session
  clockin export                                 # export all to CSV
  clockin export --tag work --out report.csv     # filtered export
  clockin summary week                           # weekly summary
  clockin summary month                          # monthly summary

  Background usage (standard Linux tools):
    nohup clockin start "Task" &
    clockin start "Task" & disown
    systemd-run --user clockin start "Task"
"""

import argparse
import csv
import json
import os
import signal
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────
DATA_DIR  = Path.home() / ".clockin"
SESSIONS  = DATA_DIR / "sessions.json"
STATEFILE = DATA_DIR / "clockin.state"

# ─── ANSI Colors ──────────────────────────────────────────────────────────────
class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    CYAN    = "\033[96m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    RED     = "\033[91m"
    MAGENTA = "\033[95m"
    BLUE    = "\033[94m"
    WHITE   = "\033[97m"
    GREY    = "\033[90m"

def c(color, text):
    return f"{color}{text}{C.RESET}"

# ─── Helpers ──────────────────────────────────────────────────────────────────
def fmt_duration(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s   = divmod(rem, 60)
    if h:   return f"{h}h {m:02d}m {s:02d}s"
    if m:   return f"{m}m {s:02d}s"
    return f"{s}s"

def fmt_duration_short(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s   = divmod(rem, 60)
    if h:   return f"{h}h {m:02d}m"
    return f"{m}m {s:02d}s"

def ensure_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

def load_sessions():
    if not SESSIONS.exists():
        return []
    with open(SESSIONS) as f:
        return json.load(f)

def save_sessions(sessions):
    ensure_dir()
    with open(SESSIONS, "w") as f:
        json.dump(sessions, f, indent=2)

def append_session(session):
    sessions = load_sessions()
    sessions.append(session)
    save_sessions(sessions)
    return session

def load_state():
    if not STATEFILE.exists():
        return None
    with open(STATEFILE) as f:
        return json.load(f)

def save_state(state):
    ensure_dir()
    with open(STATEFILE, "w") as f:
        json.dump(state, f)

def clear_state():
    STATEFILE.unlink(missing_ok=True)

def divider(char="─", width=54):
    return c(C.GREY, char * width)

def parse_tags(tag_str):
    if not tag_str:
        return []
    return [t.strip().lower() for t in tag_str.split(",") if t.strip()]

def fmt_tags(tags):
    if not tags:
        return ""
    return " ".join(c(C.BLUE, f"#{t}") for t in tags)

def next_id(sessions):
    if not sessions:
        return 1
    return max(s.get("id", 0) for s in sessions) + 1

def resolve_date(date_str):
    """Resolve 'today', 'yesterday', or YYYY-MM-DD to a date string."""
    if not date_str:
        return None
    if date_str.lower() == "today":
        return datetime.now().strftime("%Y-%m-%d")
    if date_str.lower() == "yesterday":
        return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    # validate format
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return date_str
    except ValueError:
        print(c(C.RED, f"✘  Invalid date format: '{date_str}'. Use YYYY-MM-DD, 'today', or 'yesterday'."))
        sys.exit(1)

# ─── Report ───────────────────────────────────────────────────────────────────
def print_report(session):
    """Print session report. Expects a fully saved session dict."""
    title    = session.get("title", "Untitled")
    tags     = session.get("tags", [])
    sid      = session.get("id", "?")
    duration = session.get("duration", 0)
    started  = session.get("started_at", "")
    ended    = session.get("ended_at", "")

    today_str  = datetime.now().strftime("%Y-%m-%d")
    sessions   = load_sessions()
    today_sess = [s for s in sessions if s["ended_at"][:10] == today_str]
    today_secs = sum(s["duration"] for s in today_sess)
    today_count= len(today_sess)

    w = 54
    print()
    print(divider("─", w))
    print(f"  {c(C.BOLD + C.CYAN, 'Session Report')}")
    print(divider("─", w))
    print(f"  {c(C.GREY, 'ID')}       : {c(C.YELLOW, f'#{sid}')}")
    print(f"  {c(C.GREY, 'Task')}     : {c(C.WHITE + C.BOLD, title)}")
    if tags:
        print(f"  {c(C.GREY, 'Tags')}     : {fmt_tags(tags)}")
    print(f"  {c(C.GREY, 'Started')} : {c(C.YELLOW, started.replace('T', ' '))}")
    print(f"  {c(C.GREY, 'Ended')}   : {c(C.YELLOW, ended.replace('T', ' '))}")
    print(f"  {c(C.GREY, 'Duration')}: {c(C.GREEN + C.BOLD, fmt_duration(duration))}")
    print(divider("─", w))
    print(f"  {c(C.GREY, 'Sessions today')} : {c(C.MAGENTA, str(today_count))}")
    print(f"  {c(C.GREY, 'Total today')}    : {c(C.MAGENTA, fmt_duration(today_secs))}")
    print(divider("─", w))
    print()

# ─── Commands ─────────────────────────────────────────────────────────────────
def cmd_start(title, tags):
    state = load_state()
    if state:
        print(c(C.YELLOW, f"⚠  Already tracking: {state.get('title', 'Untitled')}"))
        print(c(C.GREY,   "   Run `clockin stop` first."))
        sys.exit(1)

    ensure_dir()
    now   = time.time()
    state = {"title": title or "Untitled", "started": now, "tags": tags}
    save_state(state)

    def finish(end):
        session = {
            "id":         next_id(load_sessions()),
            "title":      state["title"],
            "tags":       state.get("tags", []),
            "started_at": datetime.fromtimestamp(state["started"]).isoformat(timespec="seconds"),
            "ended_at":   datetime.fromtimestamp(end).isoformat(timespec="seconds"),
            "duration":   end - state["started"],
        }
        saved = append_session(session)
        clear_state()
        return saved

    def handle_sigint(sig, frame):
        end = time.time()
        print("\r" + " " * 70 + "\r", end="", flush=True)
        print(c(C.YELLOW, "\n⏹  Timer stopped."))
        saved = finish(end)
        print_report(saved)
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_sigint)
    tag_str = f"  {fmt_tags(tags)}" if tags else ""
    print(c(C.GREY, f"  Press Ctrl+C to stop.{tag_str}\n"))
    try:
        while True:
            elapsed = time.time() - state["started"]
            line = (
                f"  {c(C.CYAN, '⏱')}  "
                f"{c(C.BOLD, state['title'])} "
                f"{c(C.GREY, '—')} "
                f"{c(C.GREEN + C.BOLD, fmt_duration(elapsed))}"
            )
            print(f"\r{line}    ", end="", flush=True)
            time.sleep(1)
    except SystemExit:
        pass


def cmd_stop():
    state = load_state()
    if not state:
        print(c(C.RED, "✘  No active timer."))
        sys.exit(1)

    end     = time.time()
    session = {
        "id":         next_id(load_sessions()),
        "title":      state["title"],
        "tags":       state.get("tags", []),
        "started_at": datetime.fromtimestamp(state["started"]).isoformat(timespec="seconds"),
        "ended_at":   datetime.fromtimestamp(end).isoformat(timespec="seconds"),
        "duration":   end - state["started"],
    }
    saved = append_session(session)
    clear_state()
    print(c(C.GREEN, "\n✔  Timer stopped."))
    print_report(saved)


def cmd_status():
    state = load_state()
    if not state:
        print(c(C.GREY, "  No active timer."))
        return
    elapsed = time.time() - state["started"]
    started = datetime.fromtimestamp(state["started"]).strftime("%H:%M:%S")
    tags    = state.get("tags", [])
    print()
    print(f"  {c(C.CYAN, '⏱')}  {c(C.BOLD, state['title'])}")
    if tags:
        print(f"  {fmt_tags(tags)}")
    print(f"  {c(C.GREY, 'Started')} : {c(C.YELLOW, started)}")
    print(f"  {c(C.GREY, 'Elapsed')} : {c(C.GREEN + C.BOLD, fmt_duration(elapsed))}")
    print()


def cmd_log(n=10, tag_filter=None, date_filter=None):
    sessions  = load_sessions()
    date_str  = resolve_date(date_filter)

    if tag_filter:
        sessions = [s for s in sessions if tag_filter in s.get("tags", [])]
    if date_str:
        sessions = [s for s in sessions if s["ended_at"][:10] == date_str]

    if not sessions:
        print(c(C.GREY, "  No sessions found."))
        return

    recent = sessions[-n:][::-1]
    w = 58
    print()
    print(divider("─", w))
    header = f"Last {len(recent)} Sessions"
    if date_str:    header += f"  ({date_str})"
    if tag_filter:  header += f"  #{tag_filter}"
    print(f"  {c(C.BOLD + C.CYAN, header)}")
    print(divider("─", w))
    for s in recent:
        sid   = c(C.YELLOW, f"[#{s.get('id', '?'):>3}]")
        date  = s["ended_at"][:10]
        ttime = s["ended_at"][11:19]
        dur   = fmt_duration_short(s["duration"]).rjust(9)
        title = s["title"][:22].ljust(22)
        tags  = fmt_tags(s.get("tags", []))
        print(f"  {sid} {c(C.GREY, date)} {c(C.GREY, ttime)}  {c(C.WHITE, title)}  {c(C.GREEN, dur)}  {tags}")
    print(divider("─", w))
    print()


def cmd_delete(session_id):
    sessions = load_sessions()
    matched  = [s for s in sessions if s.get("id") == session_id]
    if not matched:
        print(c(C.RED, f"✘  No session with ID {session_id}."))
        print(c(C.GREY, "   Run `clockin log` to see session IDs."))
        sys.exit(1)

    s = matched[0]
    print()
    print(f"  {c(C.YELLOW, 'Delete this session?')}")
    print(f"  [#{s.get('id')}] {s['title']}  {c(C.GREY, s['ended_at'][:10])}  {c(C.GREEN, fmt_duration_short(s['duration']))}")
    confirm = input(f"\n  {c(C.GREY, 'Type')} {c(C.RED, 'yes')} {c(C.GREY, 'to confirm: ')}").strip().lower()
    if confirm != "yes":
        print(c(C.GREY, "  Cancelled."))
        return
    save_sessions([s for s in sessions if s.get("id") != session_id])
    print(c(C.GREEN, f"✔  Session #{session_id} deleted."))
    print()


def cmd_export(tag_filter=None, out=None):
    sessions = load_sessions()
    if tag_filter:
        sessions = [s for s in sessions if tag_filter in s.get("tags", [])]
    if not sessions:
        print(c(C.GREY, "  No sessions to export."))
        return

    if not out:
        ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = str(DATA_DIR / f"clockin_export_{ts}.csv")

    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "title", "tags", "started_at", "ended_at", "duration_seconds", "duration"])
        writer.writeheader()
        for s in sessions:
            writer.writerow({
                "id":               s.get("id", ""),
                "title":            s["title"],
                "tags":             ",".join(s.get("tags", [])),
                "started_at":       s["started_at"],
                "ended_at":         s["ended_at"],
                "duration_seconds": int(s["duration"]),
                "duration":         fmt_duration(s["duration"]),
            })

    print()
    print(c(C.GREEN, f"✔  Exported {len(sessions)} sessions to:"))
    print(f"   {c(C.CYAN, out)}")
    print()


def cmd_summary(period, tag_filter=None):
    sessions = load_sessions()
    if tag_filter:
        sessions = [s for s in sessions if tag_filter in s.get("tags", [])]
    if not sessions:
        print(c(C.GREY, "  No sessions logged yet."))
        return

    now = datetime.now()
    if period == "week":
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        label = f"Week of {start.strftime('%b %d, %Y')}"
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        label = now.strftime("%B %Y")

    filtered = [s for s in sessions if datetime.fromisoformat(s["ended_at"]) >= start]
    if not filtered:
        print(c(C.GREY, f"  No sessions found for {label}."))
        return

    by_day  = {}
    by_task = {}
    by_tag  = {}
    # group sessions by task name, keeping track of IDs
    task_ids = {}
    for s in filtered:
        day = s["ended_at"][:10]
        by_day[day]  = by_day.get(day, 0) + s["duration"]
        t = s["title"]
        by_task[t]   = by_task.get(t, 0) + s["duration"]
        if t not in task_ids:
            task_ids[t] = []
        task_ids[t].append(str(s.get("id", "?")))
        for tag in s.get("tags", []):
            by_tag[tag] = by_tag.get(tag, 0) + s["duration"]

    total = sum(s["duration"] for s in filtered)
    w     = 58

    print()
    print(divider("─", w))
    print(f"  {c(C.BOLD + C.CYAN, label + ' Summary')}")
    if tag_filter:
        print(f"  {c(C.GREY, 'Filtered by')} {fmt_tags([tag_filter])}")
    print(divider("─", w))
    print(f"  {c(C.GREY, 'Sessions')} : {c(C.MAGENTA, str(len(filtered)))}")
    print(f"  {c(C.GREY, 'Total')}    : {c(C.GREEN + C.BOLD, fmt_duration(total))}")

    # Daily breakdown
    print()
    print(f"  {c(C.BOLD + C.YELLOW, 'Daily Breakdown')}")
    print(divider("╌", w))
    max_day = max(by_day.values())
    for day in sorted(by_day.keys()):
        dt_label = datetime.strptime(day, "%Y-%m-%d").strftime("%a %b %d")
        bar_len  = int((by_day[day] / max_day) * 18)
        bar      = c(C.CYAN, "█" * bar_len) + c(C.GREY, "░" * (18 - bar_len))
        dur      = fmt_duration_short(by_day[day]).rjust(9)
        print(f"  {c(C.GREY, dt_label)}  {bar}  {c(C.GREEN, dur)}")

    # Top tasks with IDs
    print()
    print(f"  {c(C.BOLD + C.YELLOW, 'Top Tasks')}")
    print(divider("╌", w))
    for title, secs in sorted(by_task.items(), key=lambda x: -x[1])[:8]:
        pct   = int((secs / total) * 100)
        ids   = ", ".join(f"#{i}" for i in task_ids.get(title, []))
        t     = title[:24].ljust(24)
        d     = fmt_duration_short(secs).rjust(9)
        bar   = c(C.MAGENTA, "▪" * (pct // 5))
        print(f"  {c(C.WHITE, t)} {c(C.GREEN, d)}  {bar} {c(C.GREY, f'{pct}%')}")
        print(f"  {c(C.GREY, f'  sessions: {ids}')}")

    # Tag breakdown
    if by_tag:
        print()
        print(f"  {c(C.BOLD + C.YELLOW, 'By Tag')}")
        print(divider("╌", w))
        for tag, secs in sorted(by_tag.items(), key=lambda x: -x[1]):
            d = fmt_duration_short(secs).rjust(9)
            print(f"  {c(C.BLUE, f'#{tag:<20}')} {c(C.GREEN, d)}")

    print(divider("─", w))
    print()

# ─── Entry Point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        prog="clockin",
        description="Simple CLI time tracker — clock in, clock out.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd")

    p_start = sub.add_parser("start", help="Start a timer")
    p_start.add_argument("title", nargs="?", default="Untitled", help="Task title")
    p_start.add_argument("--tag", default=None, help="Comma-separated tags, e.g. work,urgent")

    sub.add_parser("stop",   help="Stop active timer and show report")
    sub.add_parser("status", help="Show current timer status")

    p_log = sub.add_parser("log", help="Show recent sessions")
    p_log.add_argument("-n",     type=int, default=10)
    p_log.add_argument("--tag",  default=None)
    p_log.add_argument("--date", default=None, help="today, yesterday, or YYYY-MM-DD")

    p_del = sub.add_parser("delete", help="Delete a session by ID")
    p_del.add_argument("id", type=int)

    p_exp = sub.add_parser("export", help="Export sessions to CSV")
    p_exp.add_argument("--tag", default=None)
    p_exp.add_argument("--out", default=None)

    p_sum = sub.add_parser("summary", help="Weekly or monthly summary")
    p_sum.add_argument("period", choices=["week", "month"])
    p_sum.add_argument("--tag", default=None)

    args = parser.parse_args()

    if   args.cmd == "start":   cmd_start(args.title, parse_tags(args.tag))
    elif args.cmd == "stop":    cmd_stop()
    elif args.cmd == "status":  cmd_status()
    elif args.cmd == "log":     cmd_log(args.n, args.tag, args.date)
    elif args.cmd == "delete":  cmd_delete(args.id)
    elif args.cmd == "export":  cmd_export(args.tag, args.out)
    elif args.cmd == "summary": cmd_summary(args.period, args.tag)
    else:                       parser.print_help()

if __name__ == "__main__":
    main()
