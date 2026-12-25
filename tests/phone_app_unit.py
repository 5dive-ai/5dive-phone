#!/usr/bin/env python3
"""The app road of `5dive phone`: relay.py + appadb.py + the real
bin/phone, against a fake phone that speaks the app's protocol. No Android here."""
import http.client, json, os, re, socket, stat, subprocess, sys, tempfile, threading, time
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phone")
home = tempfile.mkdtemp(); H = os.path.join(home, "phone"); fails = 0; n = 0
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
env = dict(os.environ, HOME=home, FIVEDIVE_PHONE_HOME=H, FIVEDIVE_PHONE_POLL_WAIT="1", FIVEDIVE_PHONE_OPEN_WAIT="0",
           FIVEDIVE_PHONE_RETRY_WAIT="0", FIVEDIVE_PHONE_APPROVAL_DIR=home + "/asks",
           FIVEDIVE_PHONE_APPROVAL_POLICY=home + "/policy.json", FIVEDIVE_PHONE_GRANT_UID=str(os.getuid()))
# No real owner is asked from a test: a stub 5dive answers "not sent".
os.mkdir(home + "/bin"); open(home + "/bin/5dive", "w").write("#!/bin/sh\necho not sent\n"); os.chmod(home + "/bin/5dive", 0o755)
env["PATH"] = home + "/bin:" + env["PATH"]; env.pop("FIVEDIVE_PHONE_ADB", None)

def ok(name, cond, why=""):
    global fails, n
    n += 1; fails += not cond
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  << %s" % (why,)))

def call(path, body=None, token=None, method="POST"):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    c.request(method, path, None if method == "GET" else json.dumps(body or {}), {"Authorization": "Bearer " + token} if token else {})
    r = c.getresponse(); d = r.read(); c.close()
    return r.status, (json.loads(d) if r.getheader("Content-Type", "").startswith("application/json") else d.decode())

def phone(*a, **more):
    r = subprocess.run(["bash", ROOT + "/bin/phone", *a], env=dict(env, **more), capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout, r.stderr

def raw(data):
    """Bytes straight at the port, as a caller who does not keep to HTTP would send them."""
    k = socket.create_connection(("127.0.0.1", PORT), timeout=10); k.sendall(data); out = b""
    while True:
        d = k.recv(65536)
        if not d: break
        out += d
    k.close(); return out.decode("latin-1")

UI = ('<hierarchy><node class="android.widget.FrameLayout" package="com.chat" bounds="[0,0][1080,2340]">'
      '<node class="android.widget.EditText" text="" hint="Message" package="com.chat" bounds="[0,2000][800,2100]" clickable="true"/>'
      '<node class="android.widget.Button" text="Send" package="com.chat" bounds="[800,2000][1080,2100]" clickable="true"/>'
      '<node class="android.widget.Button" text="Pay now" package="com.chat" bounds="[0,100][1080,200]" clickable="true"/></node></hierarchy>')
HIDDEN = '<hierarchy rotation="0" hidden="true"></hierarchy>'
now = {}   # what the pretend phone is like: asleep, how it answers a wake, locked, asking
done = []; run = True
def fake(token):
    ans = {}
    while run:
        try: _, cmd = call("/v1/next", ans, token)
        except OSError: return
        ans = {}
        if "op" not in cmd: continue
        done.append(cmd); ans = {"id": cmd["id"], "ok": True}
        if cmd["op"] == "info": ans.update(w=1080, h=2340, app="com.chat", screen_on=not now.get("asleep"), locked=bool(now.get("locked")), battery=80)
        if cmd["op"] == "ui": ans["xml"] = HIDDEN if now.get("asking") else UI
        if cmd["op"] == "key" and cmd["key"] in ("wakeup", "224"):
            if now.get("refuses"): ans = {"id": cmd["id"], "ok": False, "err": now["refuses"]}
            else: now["asleep"] = False
        if cmd["op"] == "key" and cmd["key"] == "menu" and now.get("swipe"): now["locked"] = False
        if cmd["op"] == "tap" and now.get("dies"): now["asleep"] = True; ans = {"id": cmd["id"], "ok": False, "err": "the screen is off"}
        if cmd["op"] == "apps": ans["apps"] = ["com.chat"]
        if cmd["op"] == "shot": ans["png"] = "iVBORw0KGgo="

# ---- off until the owner turns it on: a server with today's way sees no change ----
ok("--help says the owner turns it on", "app" in re.findall(r"5dive phone (\w+)", phone("--help")[1]))
rc, out, err = phone("app", "link"); ok("no link while it is off", rc in (69, 73) and "/c/" not in out, out + err)
open(home + "/bin/adb", "w").write('#!/bin/sh\necho "$*" >> %s/adb.log\ncase "$*" in *get-state*) echo device;; esac\n' % home); os.chmod(home + "/bin/adb", 0o755)
os.makedirs(home + "/today", mode=0o700); open(home + "/today/device", "w").write("192.0.2.7:5555\n")
phone("status", FIVEDIVE_PHONE_HOME=home + "/today"); did = open(home + "/adb.log").read()
ok("a phone connected today's way still goes through adb", "-s 192.0.2.7:5555 get-state" in did, did)
rc, out, err = phone("disconnect", FIVEDIVE_PHONE_HOME=home + "/today")
ok("and disconnects as before, with nothing of the app's left there", rc == 0 and out == "forgot 192.0.2.7:5555\n" and not [f for f in os.listdir(home + "/today") if f.startswith("app")], out + err)

relay = subprocess.Popen([sys.executable, ROOT + "/lib/relay.py", "serve", H, "--port=%d" % PORT, "--url=https://phone.example.5dive.com", "--host=0.0.0.0"],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
try:
    line = relay.stdout.readline(); ok("it listens on this server only, whatever it is told", line.startswith("relay on 127.0.0.1:"), line)
    dead = phone("app", "link")[1].strip().rsplit("/", 1)[1]
    link = phone("app", "link")[1].strip(); code = link.rsplit("/", 1)[1]
    ok("link is on the box's own https address", link.startswith("https://phone.example.5dive.com/c/"), link)
    st, page = call("/c/" + code, method="GET")
    ok("the page has Download then Connect", st == 200 and page.index("Download") < page.index("Connect</a>") and "package=ai.fivedive.phone" in page)
    ok("opening the page does not spend the code", call("/c/" + code, method="GET")[0] == 200)
    ok("a new link ends the one before it", call("/v1/pair", {"code": dead})[0] == 403 and call("/c/" + dead, method="GET")[0] == 404)
    ok("a wrong code does not pair", call("/v1/pair", {"code": "nope"})[0] == 403)
    ok("an unpaired phone gets nothing", [call(p, {}, t)[0] for p in ("/v1/next", "/v1/stopped", "/v1/x") for t in (None, "", "guess")] == [401] * 9)
    ok("nor a large upload", " 413 " in raw(b"POST /v1/pair HTTP/1.1\r\nContent-Length: 5000\r\n\r\n"))
    bad = [b'"x"', b"[" * 4000, b'{"code":"\\ud800"}', b"{"]
    got = [raw(b"POST /v1/pair HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(b) + b).split(" ")[1] for b in bad]
    ok("junk is refused, not a crash", got == ["400", "400", "403", "400"], got)
    # Behind a front that reuses lines, bytes left on one would become the next caller's request.
    inner = b"POST /v1/pair HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}"
    got = [raw(h + inner).count("HTTP/1.1 ") for h in (b"GET /x HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(inner),
           b"POST /v1/next HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n", b"POST /v1/pair HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}")]
    ok("one answer per connection: nothing can be left for the next caller", got == [1, 1, 1], got)
    raw(b"GET /c/" + code.encode() + b" x HTTP/1.1\r\n\r\n")   # must not reach the log, checked at the end
    st, r = call("/v1/pair", {"code": code, "model": "Test", "android": "13"}); tok = r.get("token")
    ok("the code pairs", st == 200 and tok)
    ok("the code works once", call("/v1/pair", {"code": code})[0] == 403 and call("/c/" + code, method="GET")[0] == 404)
    ok("the key is kept only as a hash", tok not in "".join(open(os.path.join(H, f)).read() for f in os.listdir(H) if f.endswith(".json")))
    ok("the socket is this seat's alone", stat.S_IMODE(os.stat(H + "/app.sock").st_mode) == 0o600)
    old = json.load(open(H + "/app-codes.json")); old["x"] = time.time() - 1
    code2 = phone("app", "link")[1].strip().rsplit("/", 1)[1]
    c = json.load(open(H + "/app-codes.json")); json.dump({k: 1 for k in c}, open(H + "/app-codes.json", "w"))
    ok("an expired code does not pair", call("/v1/pair", {"code": code2})[0] == 403)

    ok("with no phone the agent is told what to ask", phone("snapshot")[0] == 69)
    t = threading.Thread(target=fake, args=(tok,), daemon=True); t.start(); time.sleep(0.3)
    rc, out, err = phone("status"); ok("status", rc == 0 and "connected: Test, Android 13" in out, out + err)
    rc, out, err = phone("snapshot", "--interactive"); ok("snapshot reads the screen", '[e2] button "Send"  ⚠ send' in out, out + err)
    ok("apps", phone("apps")[1] == "com.chat\n")
    done.clear()
    text = "it's 5 % — Привет 👋\nбis"
    rc, out, err = phone("act", "--steps=" + json.dumps([{"op": "open", "app": "com.chat"}, {"op": "type", "ref": "textbox/Message", "text": text}, {"op": "tap", "ref": "button/Send"}]))
    did = [(d["op"], d.get("text") or d.get("app") or d.get("x")) for d in done if d["op"] in ("open", "tap", "type")]
    ok("open, type any text, tap: in order, once each", rc == 0 and did == [("open", "com.chat"), ("tap", 400), ("type", text), ("tap", 940)], (rc, did, err))
    log = [json.loads(l) for l in open(H + "/actions.jsonl")]
    ok("every step is in the log", [l["op"] for l in log][-3:] == ["open", "type", "tap"], log)
    done.clear()
    rc, out, err = phone("act", '--steps=[{"op":"tap","ref":"button/Pay now"}]')
    ok("paying stops for the owner, and no tap reached the phone", rc == 73 and not [d for d in done if d["op"] == "tap"], (rc, err))
    json.dump(dict.fromkeys(("pay", "publish", "send", "delete"), "ask"), open(home + "/policy.json", "w")); done.clear()
    rc, out, err = phone("act", '--steps=[{"op":"tap","ref":"button/Send"}]')
    ok("careful: sending stops too", rc == 73 and not [d for d in done if d["op"] == "tap"], (rc, err))

    # ---- a phone that sleeps, stays asleep, is locked, or is asking its owner something ----
    OPEN = '--steps=[{"op":"open","app":"com.chat"}]'
    did = lambda *ops: [d["op"] for d in done if d["op"] in ops]
    now.update(asleep=True); done.clear(); rc, out, err = phone("act", OPEN)
    ok("asleep: it is woken, then the step runs", rc == 0 and did("key", "open") == ["key", "open"], (rc, did("key", "open"), err))
    now.update(asleep=True, refuses="the screen did not turn on: notifications are off"); done.clear(); rc, out, err = phone("act", OPEN)
    ok("it will not wake: an error with what the owner taps, and no step ran", rc == 69 and "Allow notifications" in err and not out and not did("open"), (rc, out, err))
    now["refuses"] = "the screen did not turn on"; rc, out, err = phone("snapshot")
    ok("nor is a dark screen read as an empty one", rc == 69 and "power button" in err and not out, (rc, out, err))
    now.clear(); now.update(locked=True, swipe=True); rc, out, err = phone("act", OPEN)
    ok("a swipe lock is opened", rc == 0, (rc, err))
    now.clear(); now["locked"] = True; done.clear(); rc, out, err = phone("act", OPEN)
    ok("a real lock is an error, and no step ran", rc == 69 and "locked" in err and not did("open"), (rc, out, err))
    now.clear(); now["dies"] = True; rc, out, err = phone("act", '--steps=[{"op":"tap","ref":"textbox/Message"}]')
    ok("a screen that goes off under a step is named", rc == 69 and "went off" in err, (rc, err))
    now.clear(); phone("snapshot"); now["asking"] = True; rc, out, err = phone("snapshot")
    ok("Android's own question: said, not called an empty screen", rc == 0 and "asking your owner" in out and "off or locked" not in out, out)
    ok("and in --json", json.loads(phone("snapshot", "--json")[1]).get("hidden") is True)
    done.clear(); got = [phone("act", "--steps=[%s]" % json.dumps(x)) for x in ({"op": "tap", "x": 500, "y": 1500}, {"op": "tap", "ref": "e2"}, {"op": "tap", "ref": "textbox/Message"})]
    ok("and no tap goes through it, by point, number or name", [g[0] for g in got] == [69] * 3 and all("asking your owner" in g[2] for g in got) and not did("tap"), got)
    done.clear(); rc, out, err = phone("act", '--steps=[{"op":"key","key":"back"}]')
    ok("back still works, to leave it", rc == 0 and did("key") == ["key"], (rc, err))
    now.clear()

    call("/v1/stopped", {"stopped": True}, tok); run = False; t.join(5)
    # the fake's last poll may have said "back": press Stop again, as the last word
    call("/v1/stopped", {"stopped": True}, tok); done.clear()
    rc, out, err = phone("snapshot")
    ok("after Stop the agent gets nothing and is told so", rc == 69 and "pressed Stop" in err and not done, (rc, err))
    # A dead old poll must not swallow the command meant for the phone that came back.
    got = {}
    def poll(k): got[k] = call("/v1/next", {}, tok)[1]
    a = threading.Thread(target=poll, args=("old",)); a.start(); time.sleep(0.2)
    b = threading.Thread(target=poll, args=("new",)); b.start(); time.sleep(0.2)
    k = socket.socket(socket.AF_UNIX); k.connect(H + "/app.sock"); k.sendall(b'{"op":"info"}\n'); a.join(); b.join(); k.close()
    ok("a newer connection replaces the old one", got["old"] == {} and got["new"].get("op") == "info", got)
    ok("a command is never handed out twice", call("/v1/next", {"id": got["new"]["id"], "ok": True}, tok)[1] == {})
    r = subprocess.run([sys.executable, ROOT + "/lib/appadb.py", "shell", "rm", "-rf", "/sdcard"], env=env, capture_output=True, text=True)
    ok("there is no shell on this road", r.returncode != 0 and "not something the app does" in r.stderr)
    # A second phone: the first is out at once, even with its line still open.
    got = {}; code3 = phone("app", "link")[1].strip().rsplit("/", 1)[1]
    a = threading.Thread(target=poll, args=("first",)); a.start(); time.sleep(0.2)
    tok2 = call("/v1/pair", {"code": code3, "model": "Two\nlines", "android": "14"})[1]["token"]
    k = socket.socket(socket.AF_UNIX); k.connect(H + "/app.sock"); k.sendall(b'{"op":"info"}\n'); a.join(); k.makefile().readline(); k.close()
    ok("the first phone's open line gets no command", got["first"] == {}, got)
    ok("and its key is dead", call("/v1/next", {}, tok)[0] == 401 and call("/v1/stopped", {"stopped": True}, tok)[0] == 401)
    k = socket.socket(socket.AF_UNIX); k.connect(H + "/app.sock"); k.sendall(b'{"op":"state"}\n'); st = json.loads(k.makefile().readline()); k.close()
    ok("the phone's name cannot add lines for the agent to read", st["model"] == "Twolines", st)
    code4 = phone("app", "link")[1].strip().rsplit("/", 1)[1]
    rc, out, err = phone("disconnect")
    ok("disconnect ends the key and the open link", rc == 0 and call("/v1/next", {}, tok2)[0] == 401 and call("/v1/pair", {"code": code4})[0] == 403 and not os.path.exists(H + "/device"), (rc, out, err))
    code5 = phone("app", "link")[1].strip().rsplit("/", 1)[1]; tok3 = call("/v1/pair", {"code": code5})[1]["token"]
    relay.terminate(); relay.wait()
    rc, out, err = phone("disconnect"); left = json.load(open(H + "/app.json"))
    ok("and with the relay down too", rc == 0 and left == {} and json.load(open(H + "/app-codes.json")) == {}, (rc, err, left))
finally:
    run = False; relay.terminate()
err = relay.stderr.read()
ok("the relay log never holds a code or a key", code not in err and tok not in err)
print("%d arms, %d failed" % (n, fails)); sys.exit(bool(fails))
