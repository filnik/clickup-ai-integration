# Getting started

For people who don't write software. If you're a developer, read the [README](README.md) instead.

## What this does

You give it a recording of a meeting — an `mp3` or an `mp4`, whatever your phone or Zoom produced.
You get back written minutes, split by who said what, and a list of the tickets it thinks should be
opened or updated in ClickUp. It shows you all of it and **changes nothing until you say yes**.

If you want, it can also keep a knowledge base about your product up to date: every call, it reads
what was decided and proposes what to change.

## What you need first

**Be warned: the setup is the annoying part.** Once it's done you never touch it again, but let's
not pretend it's one click.

**1. Claude Code.** There's a **desktop app** for Mac and Windows — download that. You don't need the
terminal version, and you don't need to know what a terminal is.

**2. A ClickUp account** with a board you can write to. You'll need an API token, which sounds
technical but is four clicks: in ClickUp, your avatar (bottom-left) → *Settings* → *Apps* →
*API Token* → *Generate*. Copy the string that starts with `pk_`.

**3. Two programs, once, only if you want transcription.** This is the genuinely annoying one. To
turn audio into text, your computer needs `ffmpeg` and `whisper`. On a Mac, the setup will offer to
install them for you — but they arrive through a tool called Homebrew, which needs your administrator
password and, if it isn't installed yet, a couple of lines in the terminal.

> **Honest advice**: if this step makes you uncomfortable, ask a technical colleague. It's ten
> minutes, it's done once, and after that you never see the terminal again. There's no version of
> this that avoids the step — anyone telling you otherwise hasn't tried it.
>
> You can skip these two programs entirely if you only want to work with tickets and don't need
> recordings transcribed.

**4. A folder.** Make one, anywhere — `Meetings`, on your Desktop, is fine. This is where you'll drop
the recordings and where the notes will appear.

## Setting it up

Open your folder in Claude Code (*File → Open Folder*), then type these two things.

First, install the plugin:

```
/plugin marketplace add filnik/clickup-ai-integration
```

Then let it configure everything:

```
/clickup:setup
```

It will ask you questions — the token, which board is yours (**by name**; you'll never have to hunt
for an id), who's usually in these calls. It writes the configuration itself. **You should not have
to open or edit any file.** If you're ever asked to, something has gone wrong — say so.

At the end it runs a real check against your board. If it shows your tasks, you're done.

## Using it

Drop the recording into your folder. Then say, in your own words:

> take the notes for this meeting

or

> transcribe the call and tell me which tickets to open

Then wait. **A 70-minute call takes about 8 minutes to transcribe** — that's normal, it's your own
computer doing the work, and nothing is being sent to a transcription service. The first time is
slower still, because it downloads a ~550 MB language model. Once.

When it's done you get:

- **the minutes** — key points, decisions, and the cleaned-up transcript labelled by speaker;
- **the proposed tickets** — what it would create, update, or comment on;
- **a preview** — it shows you exactly what it would do in ClickUp, and asks.

Nothing reaches ClickUp until you answer yes. If you don't answer, nothing happens.

## What it will not do

These are guarantees, not good intentions:

- **It won't touch ClickUp without an explicit yes.** Silence is not consent — if you walk away, it
  stops and waits.
- **It won't overwrite anything.** Updating a ticket **adds** a new dated section underneath what's
  already there. Nothing you wrote is ever replaced or deleted.
- **It won't invent names.** If it can't tell who's speaking, it writes `SPEAKER 1`, `SPEAKER 2`
  rather than guessing at your colleagues.
- **It won't duplicate tickets.** Run it twice on the same meeting and it skips what it already made.
- **It won't quietly rewrite your knowledge base.** Depending on how you set it up, it either hands
  you a list of proposed changes, or asks before each one.

## The knowledge base, and the one thing that can kill it

If you turn it on, every call produces a set of proposed changes, sorted so you know where to look:

- 🔴 **contradicts something already written** — needs your decision;
- 🟡 **something new**;
- 🟢 **more detail on something already there**.

Usually only the 🔴 need real attention. That's the point of the sorting.

**The honest warning**: a knowledge base dies quietly. Not from a bug — from nobody feeding it. It
stays useful exactly as long as you keep running it after your calls. Skip three months of meetings
and it becomes a folder of stale text that confidently tells you things that stopped being true.

There's no automation that saves you here. The rhythm of your meetings *is* the maintenance. Each
document carries the date it was last confirmed, so you can always ask *"what in here hasn't been
checked in six months?"* — and you should, occasionally.

## When something goes wrong

| What you see | What it means |
|---|---|
| *"token not found"* | The ClickUp token isn't set up. Run `/clickup:setup` again. |
| The transcription seems frozen | It probably isn't. 70 minutes of audio ≈ 8 minutes of work, and the very first run also downloads 550 MB. Give it time. |
| It found no tickets, or imported nothing | Often the language setting. If your board is in Italian but it's configured for English, it looks for the wrong words and quietly finds nothing. Ask it to check `locale` in your configuration. |
| *"command not found"* | The plugin isn't installed in this folder. Re-run the `/plugin marketplace add` line above. |

You can always just describe the problem in your own words and ask what's wrong. That's the whole
point of the thing.
