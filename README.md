# 5dive phone

<p align="center">
  <img src="docs/hero.webp" width="640" alt="A scrappy robot on a sofa, using a phone">
</p>

**A spare Android phone for your AI employees.** They read the screen, tap and type in any Android
app, and ask you before they pay.

Works with any agent 5dive runs: Claude Code, Codex and more. Free and open source.

[5dive.ai/phone](https://5dive.ai/phone) · [Walkthrough](https://blog.5dive.ai/blog/ai-agent-control-android-phone/) · [5dive](https://github.com/5dive-ai/5dive)

```
  Your server (agent)  ──── Tailscale ────  Spare Android phone
                                            on a charger
  "post our video on TikTok with this week's trending sound"
     1. reads the screen
     2. taps and types        picks the sound, writes the caption
     3. about to pay?         it asks you first
```

## What it's for

- **Testing the app your coding agent just built.** Onboarding, permissions, the button the
  keyboard hides. Each bug comes back with a screenshot and the steps.
- **Watching rivals' apps.** Every Monday: the paywall, the prices, the trial, and the discounts
  they only show inside the app.
- **Checking ad links.** It taps every link on a real phone before the campaign goes live.
- **Posts your scheduler can't finish.** A trending sound from TikTok's own library, a poll on
  an Instagram Story.

## Show it once, it repeats

Show your agent a phone task once, like "post this to Instagram every morning". It saves the taps
as a routine and asks you to approve it. Then it repeats on its own, with no AI and no cost per run.

If a screen looks different, it stops and tells you which step. It never guesses its way through.

## The use-phone skill

The plugin ships with a [use-phone skill](phone/skills/use-phone/SKILL.md), so your agent already
knows how to drive the phone. You just name the job, like "test the sign-up in tonight's build".

## Install

You need 5dive first. On Ubuntu or Debian it's one command:

```sh
curl -fsSL https://install.5dive.ai | sudo bash
```

Then add the phone:

```sh
sudo 5dive plugin add 5dive-ai/5dive-phone
sudo 5dive phone setup   # installs adb, Android's own debugging tool
sudo 5dive init          # your first agent, after setup so it gets the phone
```

Already on 5dive? Tell your agent "add phone control".

## Connect the phone (once, about 5 minutes)

Use a spare phone, not your own: its screen lock gets switched off. Keep it on a charger, then
tell your agent "connect my phone". It walks you through these steps:

1. **Settings › About phone**, tap **Build number** seven times. (Samsung: it is under Software
   information.)
2. Install **Tailscale** on the phone and sign in with the same account as your server.
3. In **Developer options**, turn on **Stay awake** and **Disable adb authorization timeout**
   (Android 11+). Set **Screen lock** to None or Swipe.
4. Turn on **Wireless debugging** and tap **Pair device with pairing code**. Give your agent the
   6-digit code and the port shown under it. Keep that screen open until it says it's connected.
5. If the phone asks **"Allow debugging?"**, tick Always allow and tap Allow.

<p>
  <img src="docs/1-dev-options.png" width="250" alt="Developer options on, with Wireless debugging switched on">
  <img src="docs/3-auth-timeout.png" width="250" alt="Wireless debugging and Disable adb authorization timeout both on">
  <img src="docs/2-wireless-debugging.png" width="250" alt="The Wireless debugging screen with Pair device with pairing code">
</p>

Tailscale is the only app you install. The agent uses adb, which ships inside Android, and a
dropped connection comes back by itself.

## You decide what it does alone

Paying always asks you first, as an Approve button in Telegram. Sending, posting and deleting go
ahead and are logged, unless you switch to careful:

```sh
sudo 5dive phone approvals policy set careful   # ask before sending, posting and deleting too
```

A saved routine asks you once, when it is saved, and again whenever it changes.

The same switch covers [5dive browser](https://github.com/5dive-ai/5dive-browser), which
handles websites. The phone is for apps.

## Limits

- **A locked phone can't be used.** Set the screen lock to None or Swipe.
- **After a restart**, switch Wireless debugging back on. The agent finds the phone by itself: no
  port, no new code.
- **Android only** for now.
- **Some apps refuse to run** with developer mode on, banking apps most of all. Some ban
  automated taps: check an app's terms before you hand it over.

## Android app, early preview

We are building an app that replaces the steps above. The owner scans a code, installs it and turns
on one switch: no Tailscale, no developer mode, and it comes back by itself after a restart. A sign
on the screen shows when your AI employee is using the phone, with a Stop button on it.

**It is not released yet.** You can build it from source and try it, but Google may block the install,
because the app does not come from its store. Until it is released, connect your phone with the steps
above.

How to build and try it: [`phone/app/README.md`](phone/app/README.md).

## More

- What the agent runs: [`phone/README.md`](phone/README.md)
- Changes: [`CHANGES.md`](CHANGES.md) · Contributing: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Apache 2.0, see [`LICENSE`](LICENSE). Part of [5dive](https://5dive.ai).
