# 5dive Phone, the Android app (early preview)

**Not released yet.** There is no download, and Google may block the install of an app that does not
come from its store. Today's way to connect a phone is in the [main README](../../README.md).

With this app the owner scans a code, installs one file and turns on one switch. No Tailscale, no
developer mode, and the phone comes back by itself after a restart.

## What is here

- `src/`: plain Java, no libraries. `PhoneService` is the accessibility service, which Android starts
  again after every restart. `Link` asks the server for the next command over HTTPS. `Hands` is
  everything the app can do. `Sign` is the in-use sign with Stop on it.
- `../lib/relay.py`: the server half. It listens on 127.0.0.1 only, behind the server's own HTTPS.
- `../lib/appadb.py`: answers the calls `bin/phone` makes, so the owner's approvals, the log and
  routines are the same code as with a phone connected today's way.

## Build it

You need a JDK (11 or newer) and the Android SDK with `build-tools;35.0.0` and `platforms;android-35`.
Make your own signing key first, and keep it out of the repo:

```sh
export ANDROID_HOME=~/android-sdk
export KS_PASS='<a password>'
keytool -genkeypair -keystore ~/my-phone.jks -storepass:env KS_PASS -alias phone \
  -keyalg RSA -keysize 2048 -validity 10000 -dname CN=phone
bash phone/app/build.sh ~/5dive-phone.apk ~/my-phone.jks
```

This build pairs only with a server on a `5dive.com` address. For your own test server, add
`test <ca.pem>`: that build takes any address and trusts your certificate, so never give it to anyone.

## Try it

Nothing runs until you start it. Point an HTTPS address at the port, then:

```sh
5dive phone app serve --port=<port> --url=https://<that address> --apk=<file>
5dive phone app link          # a one-time link: open it on the phone
5dive phone disconnect        # the phone's key stops working at once
```

The server half has its own test, with a pretend phone: `python3 tests/phone_app_unit.py`.

## What it keeps to

- It is off until the owner turns it on, on the phone.
- A setup link works once, for 30 minutes, and a new one ends the one before it. Opening a link only
  asks: the owner reads which server it is and taps Connect.
- One phone at a time. Pairing another one ends the first.
- Stop works at once and survives a restart. Only the owner can start it again: the AI employee cannot
  open or tap this app.
- A command is handed to the phone once and never repeated.
