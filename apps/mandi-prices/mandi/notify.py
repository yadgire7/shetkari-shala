"""One short email per run, with the ready-to-paste messages inside.

It says only what the admin must read or do; record counts and other routine
details go to the run log.

Mail settings come only from environment variables (GitHub Secrets in
Phase 3, `.env` locally). Before anything is sent or saved, every known secret
value is scrubbed from the subject and body, so a secret can never leave in
an email even if some error message happened to contain one.
"""
from __future__ import annotations

import datetime as dt
import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from pathlib import Path

SECRET_ENV = ("DATA_GOV_IN_API_KEY", "SMTP_PASSWORD")
MAIL_ENV = ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM", "MAIL_TO")
# To post both, the admin pastes both: neither message repeats the other.
POST_ORDER = ("prices", "weather")
POST_LABELS = {"prices": "PRICES", "weather": "WEATHER"}
POST_END = "--- end ---"
MARKS = {"OK": "✅", "WARN": "⚠️", "FAIL": "❌", "TEST": "✅"}


def post_start(kind: str) -> str:
    return f"--- {POST_LABELS[kind]}: copy below ---"


def stamp(moment: dt.datetime) -> str:
    """"22 Dec 6:26 am"."""
    return f"{moment.day} {moment:%b} {moment.hour % 12 or 12}:{moment:%M} {'am' if moment.hour < 12 else 'pm'}"


class MailError(Exception):
    """Sending failed; the message says at which stage, never with a setting's value."""


class NotConfigured(Exception):
    """Mail settings are missing, so the email was saved to a file instead."""


@dataclass
class Report:
    status: str                      # OK, WARN, FAIL or TEST
    when: str                        # "22 Dec 6:26 am"
    posts: dict[str, str] = field(default_factory=dict)
    summary: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)    # short lines the admin should see
    to_fix: list[str] = field(default_factory=list)   # names still in English
    info: list[str] = field(default_factory=list)     # routine details, for the run log only
    log_url: str | None = None
    tag: str = ""                    # e.g. SHADOW during the trial week


def scrub(text: str, env=os.environ) -> str:
    for name in SECRET_ENV:
        value = (env.get(name) or "").strip()
        if len(value) >= 6:
            text = text.replace(value, f"[{name} removed]")
    return text


def subject(report: Report) -> str:
    kinds = [k for k in POST_ORDER if report.posts.get(k)]
    if report.status == "FAIL":
        what = "Price run failed" + (", weather ready to post" if kinds else "")
    elif report.status == "TEST":
        what = "Test email"
    elif kinds:
        what = " and ".join(kinds).capitalize() + " ready to post"
    else:
        what = "Nothing to post"
    if report.status == "WARN":
        what += ", please check"
    tag = f"[{report.tag}] " if report.tag else ""
    return f"{tag}{MARKS[report.status]} {what}, {report.when}"


def body(report: Report, max_warnings: int = 40, full: bool = False) -> str:
    """The email: what happened, anything wrong, then the messages to paste.

    `full` is the run log's copy: every warning, and the routine details.
    """
    blocks = [report.summary]
    if report.warnings:
        shown = report.warnings if full else report.warnings[:max_warnings]
        more = len(report.warnings) - len(shown)
        blocks.append(["Please check:"] + [f"- {w}" for w in shown]
                      + ([f"- ...and {more} more in the run log"] if more else []))
    posts = [k for k in POST_ORDER if report.posts.get(k)]
    blocks += [[post_start(kind), report.posts[kind].strip("\n"), POST_END] for kind in posts]
    last = list(report.notes)
    if report.to_fix and posts:      # not worth a line when there is nothing to post
        names = ", ".join(report.to_fix[:10]) + (", ..." if len(report.to_fix) > 10 else "")
        last.append(f"To fix: {len(report.to_fix)} name{'s' * (len(report.to_fix) != 1)} still in English ({names})")
    if report.log_url:
        last.append(f"Log: {report.log_url}")
    blocks.append(last)
    if full:
        blocks.append([f"Status: {report.status}"] + [f"- {i}" for i in report.info])
    return "\n\n".join("\n".join(b) for b in blocks if b) + "\n"


def message(report: Report, env=os.environ) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = scrub(subject(report), env)
    msg["From"] = env.get("MAIL_FROM", "mandi-prices@localhost")
    msg["To"] = env.get("MAIL_TO", "admin@localhost")
    msg.set_content(scrub(body(report), env), charset="utf-8")
    return msg


def send(report: Report, env=os.environ, smtp_ssl=smtplib.SMTP_SSL, smtp=smtplib.SMTP) -> None:
    missing = [name for name in MAIL_ENV if not (env.get(name) or "").strip()]
    if missing:
        raise NotConfigured("mail settings missing: " + ", ".join(missing))
    msg = message(report, env)
    host = env["SMTP_HOST"].strip()
    try:
        port = int(str(env.get("SMTP_PORT") or 465).strip())
    except ValueError:
        raise MailError("SMTP_PORT is not a number; use 465 (SSL) or 587 (STARTTLS)") from None
    mode = "SSL" if port == 465 else "STARTTLS"
    context = ssl.create_default_context()
    stage = "connecting"
    try:
        if port == 465:
            server = smtp_ssl(host, port, context=context, timeout=30)
        else:
            server = smtp(host, port, timeout=30)
        with server:
            if port != 465:
                stage = "starting TLS"
                server.starttls(context=context)  # never send the password unencrypted
            stage = "logging in"
            server.login(env["SMTP_USER"].strip(), env["SMTP_PASSWORD"].strip())
            stage = "sending"
            server.send_message(msg)
    except Exception as err:
        # Says where it failed without printing any setting: GitHub would hide
        # them anyway, and a host or port is enough to guess the mailbox.
        hint = {"connecting": " Check SMTP_HOST and SMTP_PORT.",
                "starting TLS": " Port 465 needs SSL; 587 needs STARTTLS.",
                "logging in": " Check SMTP_USER and the app password (not the login password)."
                }.get(stage, "")
        raise MailError(f"{stage} ({mode}) failed: {type(err).__name__}: {err}.{hint}") from err


def save(report: Report, path: Path, env=os.environ) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(message(report, env)))
    return path


def log_url(env=os.environ) -> str | None:
    server, repo, run = (env.get(k) for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{server}/{repo}/actions/runs/{run}" if server and repo and run else None
