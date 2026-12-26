# 5dive phone — changelog

One plugin, one repo, one changelog. The 0.1.0 entry was carried over from
`5dive-ai/5dive-plugins/CHANGES.md`, where the plugin started (DIVE-9064, 5dive-plugins#359).

## 0.6.0 — what is the owner's alone (DIVE-11757)

An AI employee using a phone where the owner is signed in to 5dive could open it and approve its own
request. Now it cannot, under any policy (yolo included) and with any `--approved`. The server checks
before each step, and the 5dive Phone app 0.4.0 checks again by itself.

- **The 5dive app**: not opened (by step, link, icon or notification), read, pictured, typed in or tapped.
- **Our signed-in pages** in a browser on the phone, partner addresses included. Our public pages still open.
  Where a browser shows no address, `snapshot` says what is not covered.
- **Approve, Decline and Allow** (and the same words in other languages) in Telegram, WhatsApp and other
  chat apps, in their web pages, and on a notification. Send still works as before.
- **A 5dive notification**, its buttons included.
- A routine recorded before this stops at such a step (exit 65). A refused step is exit 73.
- A phone with an older app is told "Get the update". Until then only the server's check holds there.

Still open: an ask's button in other words ("Done", or an option of a question), and an answer typed to a
bot; a chat app that is not on the list (`app/res/raw/owner.txt`); a browser that shows no address and a
page whose title does not name us; over adb, a notification that pops up over another app; and a server
that talks to the phone with adb itself, past this plugin.
A picture taken while a browser's own dialog lies over our page can show the page behind it.

Stricter than it needs to be: while a 5dive notification is showing, the whole notification shade is
refused, other apps' notifications too. Home closes it, and the apps work as usual.

## 0.5.0 — a sleeping phone wakes, or says it did not (DIVE-11581)

- **The 5dive Phone app 0.3.0 asks for notifications during set-up.** Samsung ignores an app that turns the
  screen on while its notifications are off. If they are off, the app says so and has a button. When the
  first way to wake the screen is refused, the app tries a second one.
- A screen that stays off, or a phone that stays locked, is an error (exit 69) with the words for the
  owner. Before, `act` went on in the dark and looked done.
- Android 14 and newer hides its own questions (may this app see your contacts?) from the app. The
  snapshot now says Android is asking the owner, and a tap by position through such a question is refused.
- The set-up screen names Samsung's extra "Installed apps" page, and opens it directly where it can.
- `5dive phone app status --json` says when the phone was connected (`pairedAt`, unix seconds), so the
  screen can tell a second phone of the same model from the first one (DIVE-11596).

## 0.4.0 — Phone control: the 5dive Phone app (DIVE-11581)

- **Connect a phone with one code.** The owner turns Phone control on, scans a code, installs the
  5dive Phone app and turns on one switch. No Tailscale, no developer mode, nothing to do after a
  restart. A phone connected the older way keeps working as it did.
- `sudo 5dive phone app on|off|link` and `5dive phone app status`. ON runs one small service for the
  whole server, under a user of its own that can reach nothing else, at `/phone-link/` on the server's
  own HTTPS address. No port is opened. Every AI employee on the server can use that phone; only the
  owner can connect one or drop it. OFF ends the phone's key at once.
- The app is in the plugin (`phone/app/release/`), always signed with the same key. When an update
  brings a newer one, the app on the phone offers it.
- A server on an address of its owner's own works too: the app names it and asks first.
- The app and its setup page speak 13 languages.

## 0.3.0 — routines: shown once, repeated with no AI (DIVE-9347)

- `act --record=<name>` keeps a run's steps as a routine: each control by name (`button/Share`),
  the app it ran on, never the text typed into a sign-in box (password, PIN or code box, or any box on
  a screen with a password box; marked `secret`, given at each run with `--values`, never logged).
- The save asks the owner like a stop does (browser ask format, Approve button,
  `sudo 5dive browser approve <id>`). The grant is bound to the hash of the name and steps and kept;
  re-recording or a hand edit changes the hash, so the routine waits for a new yes.
- `replay <name>` runs it in one call with no model. Before each step it checks the app, the control by
  name, and that a tap would not now pay, post, send or delete when the recorded step did not. A failed
  check stops the replay (exit 65): nothing after it runs, and it names the step, what was wrong and
  gives a screenshot and a line for the owner. `--wake-on-stop` wakes the seat's agent for cron runs.
  No self-repair in v1.
- `routine ls | show | forget`. Text typed into a sign-in box is no longer written to `actions.jsonl` by
  any act.
- Harness: 160 arms (44 new); 5 mutations (a model call in replay, no app check, approval ignored, the
  sign-in text kept, no kind check) each turn arms red. Live on the redroid rig (Android 13): a 9-step
  Contacts routine recorded, its save asked, replay refused before the yes, then run from Settings with
  0 model clients among the programs it ran (strace) and the contact added; a Contacts duplicate
  dialog stopped it at step 7 and a notification permission dialog at step 3, nothing saved either time.

## 0.2.0 — typing in any language; a restart needs one switch, not a port (DIVE-9242)

- `type` takes any text: Cyrillic, accents, emoji, line breaks. Plain English text still goes through
  adb's `input text`; anything else is pasted. `lib/type.dex` (our own code, built reproducibly from
  `android/` by `android/build.sh`, sha256 in `lib/type.dex.sha256`) is copied to
  `/data/local/tmp` for that step, run with Android's `app_process` as the adb shell user to set the
  clipboard (marked sensitive, without the "Copied" panel), a Paste key types it, then the clipboard is
  emptied and the file deleted. No app is installed. A pasted line break never sends. A type step is
  capped at 4000 characters. Text containing a literal `%s`, which `input text` turned into a space, is
  pasted too.
- After a restart the owner only switches Wireless debugging back on: the next command finds the port
  it picked (`lib/ports.py` tries the phone's ephemeral ports, a few hundred at a time), connects with
  the existing pairing and pins 5555 again. `connect <ip>` with no port does the same. Exit 69 now
  tells a phone that is off or off Tailscale apart from one whose Wireless debugging is still off.
- Websites are no longer listed as a limit: the README says they go through the agent's own browser.
- Harness: 116 arms (19 new; 19 red on 0.1.1). Live on the redroid rig (Android 13 and 15): "Мария Ž 👋"
  typed into Contacts and read back, nothing left in `/data/local/tmp`; adbd moved to a random port
  was found in 8.5 s and pinned back to 5555.

## 0.1.1 — the phone plugin's own repo (DIVE-9230)

- The plugin now lives at `5dive-ai/5dive-phone` and installs with
  `sudo 5dive plugin add 5dive-ai/5dive-phone`. The manifest's `homepage` names this repo. The code is
  byte-for-byte 0.1.0. `phone@5dive-plugins` keeps working: that copy is a mirror of this repo's
  `phone/`, checked on every 5dive-plugins pull request.

## 0.1.0 — your agent uses apps on a spare Android phone (DIVE-9064)

- New plugin `phone` (`5dive phone`). It drives an Android phone the owner sets aside, over adb on the phone's Tailscale address; the screen is read with uiautomator and taps and typing go through `input`, both part of Android, so nothing is installed on the phone and no third-party code runs on either side. Same shape as the browser: `snapshot` prints controls with refs (`[e3] button "Send"  ⚠ send`, or by name `button/Send`), `act --steps=[…]` opens apps and links, taps, types, scrolls and presses keys, `screenshot` saves a private PNG. `guide` and `connect` cover the one-time setup (Developer options, Wireless debugging pairing, then adb's fixed port 5555); after a phone restart every command exits 69 with the words to send the owner.
- Sending, posting, paying and deleting follow the owner's browser policy (the same file): a tap on such a control, or a step the agent labels with `kind`, stops with exit 73 BEFORE any step runs when the policy says ask (a money button — Send money, Send payment, Request money, Withdraw, Send $50 or Send 50 USD, and Geld senden, Überweisen, Enviar dinero, Transferir, Virement, Отправить деньги, Перевод — is paying, so the default asks for it), writes the ask in the browser's format and hands it to `5dive owner-ask`, so the owner's Approve button and `sudo 5dive browser approve <id>` answer it. The grant fits those exact steps on that phone, once, for 30 minutes. Every step is logged to the seat's `~/.5dive/phone/actions.jsonl` (0600).
- Harness: `tests/phone_unit.sh` against a fake adb. Live arm on the redroid rig (Android 13): Contacts opened, text typed and read back from the snapshot; a Send under careful stopped with nothing typed, the approved re-run sent, the spent grant was refused.
