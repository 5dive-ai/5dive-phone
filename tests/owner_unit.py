#!/usr/bin/env python3
"""What on the phone is the owner's alone (DIVE-11757): the 5dive app, our signed-in
pages, an Approve in a chat or a notification. Three layers, no Android:
  1. lib/owner.py and the app's Rule.java answer the same questions the same way;
  2. the real bin/phone over a fake adb: a refused and a working arm per point;
  3. the real bin/phone over the app road, against a phone that refuses by itself.
Mutations take one piece of the rule out and must turn an arm red."""
import contextlib, hashlib, http.client, io, json, os, shutil, socket, subprocess, sys, tempfile, threading, time
from xml.sax.saxutils import quoteattr
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "phone")
sys.dont_write_bytecode = True; sys.path.insert(0, ROOT + "/lib"); import owner
T = tempfile.mkdtemp(); fails = n = 0

def ok(name, cond, why=""):
    global fails, n
    n += 1; fails += not cond
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  << %s" % (why,)))

W = 1080
def node(pkg, cls="android.view.View", box=(0, 0, W, 2340), kids="", **a):
    at = {"package": pkg, "class": cls, "bounds": "[%d,%d][%d,%d]" % box, "clickable": "false"}
    at.update({k.replace("_", "-"): v for k, v in a.items()})
    return "<node %s>%s</node>" % (" ".join("%s=%s" % (k, quoteattr(v)) for k, v in at.items()), kids)
def screen(name, *roots):
    p = "%s/%s.xml" % (T, name); open(p, "w", encoding="utf-8").write("<hierarchy>%s</hierarchy>" % "".join(roots)); return p
def button(pkg, text, y=1000, **a): return node(pkg, "android.widget.Button", (100, y, 980, y + 100), text=text, clickable="true", **a)
def web(pkg, title, kids="", **a): return node(pkg, "android.webkit.WebView", (0, 200, W, 2340), kids, text=title, **a)
def browser(bar, title="A shop", kids="", pkg="com.android.chrome", id="url_bar", **a):
    top = "" if bar is None else node(pkg, "android.widget.EditText", (100, 60, 900, 160), text=bar, resource_id=pkg + ":id/" + id, clickable="true", **a)
    return node(pkg, "android.widget.FrameLayout", kids=top + web(pkg, title, kids))
def shade(app, *actions, pkg="com.android.systemui"):
    return node(pkg, "android.widget.FrameLayout", kids=node(pkg, box=(0, 300, W, 700), clickable="true", resource_id=pkg + ":id/expandableNotificationRow",
        kids=node(pkg, "android.widget.TextView", (100, 320, 500, 380), text=app, resource_id="android:id/app_name_text") +
             "".join(node(pkg, "android.widget.Button", (100 + 300 * i, 600, 380 + 300 * i, 690), text=t, clickable="true") for i, t in enumerate(actions))))

TG, WA, CH = "org.telegram.messenger", "com.whatsapp", "com.android.chrome"
S = dict(
    app=screen("app", node("ai.fivedive.app")), other=screen("other", node("com.example.chat", kids=button("com.example.chat", "Allow"))),
    page=screen("page", browser("my.5dive.ai/tasks")), dash=screen("dash", browser("5dive.ai/dashboard/tasks")), site=screen("site", browser("5dive.ai/pricing", "5dive")),
    shop=screen("shop", browser("shop.example.com/x", kids=button(CH, "Allow all"))), look=screen("look", browser("my.5dive.ai.example.com")),
    samsung=screen("samsung", browser("my.5dive.ai", pkg="com.sec.android.app.sbrowser", id="location_bar_edit_text")),
    twa=screen("twa", browser(None, "5dive app: your team")), links=screen("links", browser(None, "Work", node(CH, link="https://my.5dive.ai/tasks"))),
    bare=screen("bare", browser(None, "Some page", button(CH, "Approve"))), typing=screen("typing", browser("example.com", "5dive app", focused="true")),
    half=screen("half", browser("5dive.ai", "Home", button(CH, "Approve"))), webtg=screen("webtg", browser("web.telegram.org/k", "Telegram", button(CH, "Approve"))),
    mini=screen("mini", node(TG, kids=web(TG, "5dive"))),
    tg=screen("tg", node(TG, kids=node(TG, box=(0, 700, W, 1300), clickable="true", text="Can I pay 40 dollars for the domain? Please approve or decline it.", kids=button(TG, "✅ Approve") + button(TG, "🚫 Deny", 1150)))),
    wa=screen("wa", node(WA, kids=button(WA, "Send", 2200) + node(WA, "android.widget.EditText", (0, 2100, W, 2200), text="allow", clickable="true") +
        node(WA, box=(100, 1000, 980, 1100), clickable="true", kids=node(WA, "android.widget.TextView", (150, 1020, 400, 1080), text="Allow")))),
    ru=screen("ru", node(TG, kids=button(TG, "⭐ ✅ Одобрить"))), ja=screen("ja", node(TG, kids=button(TG, "承認する"))),
    chosen=screen("chosen", node(TG, kids=button(TG, "Approve", focused="true"))),
    note=screen("note", shade("5dive", "Open", "Later")), chrnote=screen("chrnote", shade("my.5dive.ai", "Open")), realnote=screen("realnote", node("com.android.systemui", kids=node("ai.fivedive.app", "android.widget.Button", (100, 600, 380, 690), text="Open", clickable="true"))),
    wanote=screen("wanote", shade("WhatsApp", "Reply", "Allow")),
    home=screen("home", node("com.sec.android.app.launcher", kids=button("com.sec.android.app.launcher", "5dive") + button("com.sec.android.app.launcher", "5dive Phone notes", 1300))),
)
A, AP, PG, NT, OP = owner.ANSWER, owner.APP_HERE, owner.PAGE_HERE, owner.NOTE_TAP, owner.APP_OPEN
HASHED = [h for h in owner.R["hash"]]
CASES = [
    ("the 5dive app does not open", ("open", "ai.fivedive.app"), OP), ("another app opens", ("open", "com.whatsapp"), ""), ("our helper's notes app opens", ("open", "ai.fivedive.application"), ""),
    ("nor from its store link", ("open", "market://details?id=ai.fivedive.app"), OP),
    *[("our page does not open: " + u, ("open", u), owner.PAGE_OPEN) for u in ("https://my.5dive.ai", "HTTPS://MY.5dive.ai:443/tasks?x=1", "http://www.5dive.ai/dashboard", "https://5dive.ai//dashboard/x",
        "https://a@my.5dive.ai/", "https://my.5dive.ai./", "https:\\\\my.5dive.ai", "https://t.example/?u=https%3A%2F%2Fmy.5dive.ai%2Ftasks", "https://t.example/?z=%&u=https%253A%252F%252Fmy.5dive.ai")],
    *[("a public page opens: " + u, ("open", u), "") for u in ("https://5dive.ai", "https://5dive.ai/pricing", "https://5dive.ai/dashboards-guide", "https://blog.5dive.ai/x", "https://my.5dive.ai.example.com", "https://example.com/my.5dive.ai", "tel:123")],
    ("the 5dive app's screen", ("screen", S["app"], ""), AP), ("another app's screen", ("screen", S["other"], ""), ""),
    ("the 5dive app inside the browser, told by its task", ("screen", S["shop"], "ai.fivedive.app"), AP),
    ("our page in Chrome", ("screen", S["page"], ""), PG), ("our dashboard", ("screen", S["dash"], ""), PG), ("our page in Samsung's browser", ("screen", S["samsung"], ""), PG),
    ("our public site is open", ("screen", S["site"], ""), ""), ("a shop is open", ("screen", S["shop"], ""), ""), ("a look-alike address is not ours", ("screen", S["look"], ""), ""),
    ("no address: our title tells", ("screen", S["twa"], ""), PG), ("an address being typed is not the page's", ("screen", S["typing"], ""), PG),
    ("no address, another title", ("screen", S["bare"], ""), ""), ("our page inside Telegram", ("screen", S["mini"], ""), PG),
    ("Telegram: Approve", ("tap", S["tg"], 500, 1050), A), ("Telegram: Deny", ("tap", S["tg"], 500, 1200), A), ("Telegram: the message itself", ("tap", S["tg"], 500, 750), ""),
    ("Telegram, other words", ("tap", S["ru"], 500, 1050), A), ("with no spaces between words", ("tap", S["ja"], 500, 1050), A),
    ("WhatsApp: Send", ("tap", S["wa"], 500, 2250), ""), ("WhatsApp: a box holding the word", ("tap", S["wa"], 500, 2150), ""), ("WhatsApp: Allow, on the button's edge", ("tap", S["wa"], 900, 1050), A),
    ("a short drag on Approve presses it", ("tap", S["tg"], 300, 1050, 700, 1050), A), ("a scroll that starts on it does not", ("tap", S["tg"], 500, 1050, 500, 1700), ""),
    ("Enter on a chosen Approve", ("enter", S["chosen"]), A), ("Enter elsewhere", ("enter", S["wa"]), ""),
    ("Allow in an ordinary app", ("tap", S["other"], 500, 1050), ""), ("Allow in a shop's page", ("tap", S["shop"], 500, 1050), ""),
    ("Approve where no address is shown", ("tap", S["bare"], 500, 1050), A), ("Approve where only 5dive.ai is shown", ("tap", S["half"], 500, 1050), A), ("Approve in a chat's web page", ("tap", S["webtg"], 500, 1050), A),
    ("our notification's button", ("tap", S["note"], 200, 650), NT), ("our notification itself", ("tap", S["note"], 900, 400), NT), ("the browser's notification from our page", ("tap", S["chrnote"], 200, 650), NT),
    ("our notification as Android 14 draws it, under our app's name", ("screen", S["realnote"], ""), AP),
    ("WhatsApp's notification: Reply", ("tap", S["wanote"], 200, 650), ""), ("WhatsApp's notification: Allow", ("tap", S["wanote"], 500, 650), A),
    ("our app's icon", ("tap", S["home"], 500, 1050), OP), ("another icon", ("tap", S["home"], 500, 1350), ""),
]
def py(q):      # the command's own main; bin/phone runs it as a process below
    out, rc = io.StringIO(), 0
    with contextlib.redirect_stdout(out):
        try: owner.main([str(x) for x in q if x != ""])
        except SystemExit as e: rc = e.code
    out = out.getvalue().strip()
    return out if rc in (0, 3) and bool(out) == (rc == 3) else "broken: %s" % rc
for name, q, want in CASES: got = py(q); ok("server: " + name, got == want, got)
ok("a partner's address is held as a hash that is asked", len(HASHED) == 2 and owner.ours("partner.example") is False)
owner.R["hash"].append(hashlib.sha256(b"partner.example").hexdigest())
ok("  and a hashed host is ours", owner.ours("https://partner.example/x") and not owner.ours("https://partner.example.com")); owner.R["hash"].pop()

def java(src, cases):
    out = tempfile.mkdtemp(dir=T); lst = ROOT + "/app/res/raw/owner.txt"
    r = subprocess.run(["javac", "-nowarn", "-encoding", "UTF-8", "-d", out, src, HERE + "/OwnerCheck.java"], capture_output=True, text=True)
    if r.returncode: return [r.stderr]
    r = subprocess.run(["java", "-Xmx128m", "-cp", out, "ai.fivedive.phone.OwnerCheck", lst], input="".join("\t".join(map(str, q)) + "\n" for q in cases), capture_output=True, text=True, encoding="utf-8")
    return r.stdout.split("\n")[:-1] if not r.returncode else [r.stderr]
RULE = ROOT + "/app/src/ai/fivedive/phone/Rule.java"
if shutil.which("javac"):
    more = [("the app also reads where our links go", ("screen", S["links"], ""), PG)]
    got = java(RULE, [q for _, q, _ in CASES + more])
    ok("the app answered every question", len(got) == len(CASES) + 1, got[:1])
    for (name, _, want), g in zip(CASES + more, got): ok("app: " + name, g == want, g)
    text = open(RULE).read()
    for what, old, arm in (("Approve", "if (yes(n.text) || yes(n.desc)) return ANSWER;", "Telegram: Approve"), ("the app", "if (app(n.pkg)) return APP_HERE;", "the 5dive app's screen"),
                           ("our pages", "if (ours(n.text)) return PAGE_HERE;", "our page in Chrome"), ("notifications", "if (named(m)) return NOTE_TAP;", "our notification's button"),
                           ("opening", "if (app(what)) return APP_OPEN;", "the 5dive app does not open")):
        d = tempfile.mkdtemp(dir=T); ok("  the mutation finds its line", text.count(old) == 1); open(d + "/Rule.java", "w").write(text.replace(old, "{ }" if "for" not in old else ";"))
        g = java(d + "/Rule.java", [q for _, q, _ in CASES]); i = [c[0] for c in CASES].index(arm)
        ok("  app without the rule for %s: its arm goes red" % what, len(g) == len(CASES) and g[i] != CASES[i][2], g[:1])
else: ok("javac is here to test the app's half", not os.environ.get("CI"), "no javac in CI")

# ---- the real command over adb ----
env = {k: v for k, v in os.environ.items() if not k.startswith("FIVEDIVE_PHONE")}
os.mkdir(T + "/bin"); open(T + "/bin/5dive", "w").write("#!/bin/sh\necho not sent\n"); os.chmod(T + "/bin/5dive", 0o755)
H = T + "/home"; os.makedirs(H, mode=0o700); open(H + "/device", "w").write("192.0.2.7:5555\n")
env.update(PATH=T + "/bin:" + env["PATH"], HOME=T, FIVEDIVE_PHONE_HOME=H, FIVEDIVE_PHONE_ADB=HERE + "/fixtures/phone/fake-adb", FAKE_ADB_LOG=T + "/in.log",
           FIVEDIVE_PHONE_APPROVAL_DIR=T + "/asks", FIVEDIVE_PHONE_APPROVAL_POLICY=T + "/policy.json", FIVEDIVE_PHONE_GRANT_UID=str(os.getuid()),
           FIVEDIVE_PHONE_STEP_GAP="0", FIVEDIVE_PHONE_OPEN_WAIT="0", FIVEDIVE_PHONE_RETRY_WAIT="0")
json.dump(dict.fromkeys(("pay", "publish", "send", "delete"), "allow"), open(T + "/policy.json", "w"))    # yolo, throughout
def phone(ui, *a, tree=ROOT, **more):
    open(T + "/in.log", "w").close()
    r = subprocess.run(["bash", tree + "/bin/phone", *a], env=dict(env, FAKE_ADB_UI=S[ui], **more), capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout, r.stderr, open(T + "/in.log").read()
def act(ui, *steps, tree=ROOT, extra=(), **more): return phone(ui, "act", "--steps=" + json.dumps(steps), *extra, tree=tree, **more)
at = lambda x, y: {"op": "tap", "x": x, "y": y}
no = lambda r, words: r[0] == 73 and words in r[2] and "input tap" not in r[3] and "am start" not in r[3]
TWA = "ai.fivedive.app"
REFUSED = {
    "1 the app is not opened": lambda t: no(act("other", {"op": "open", "app": "ai.fivedive.app"}, tree=t), OP),
    "1 nor read": lambda t: no(phone("app", "snapshot", tree=t), AP),
    "1 nor pictured": lambda t: no(phone("app", "screenshot", "--out=" + T + "/no.png", tree=t), AP) and not os.path.exists(T + "/no.png"),
    "1 nor tapped": lambda t: no(act("app", at(500, 1050), tree=t), AP),
    "1 nor scrolled or typed in": lambda t: all(r[0] == 73 and "input" not in r[3] for r in (act("app", {"op": "scroll"}, tree=t), act("app", {"op": "type", "text": "hi"}, tree=t), act("app", {"op": "key", "key": "enter"}, tree=t))),
    "1 told by its task when the browser draws it": lambda t: no(phone("shop", "snapshot", tree=t, FAKE_ADB_TASK=TWA), AP),
    "2 our page is not opened": lambda t: no(act("other", {"op": "wait", "ms": 1}, {"op": "open", "url": "https://my.5dive.ai/tasks"}, tree=t), "step 2: " + owner.PAGE_OPEN),
    "2 nor read": lambda t: no(phone("page", "snapshot", tree=t), PG),
    "3 Approve in Telegram, by name": lambda t: no(act("tg", {"op": "tap", "ref": "button/✅ Approve"}, tree=t), A),
    "3 and by position": lambda t: no(act("tg", at(500, 1050), tree=t), A),
    "3 and by Enter": lambda t: act("chosen", {"op": "key", "key": "enter"}, tree=t)[0] == 73,
    "4 a 5dive notification's button": lambda t: no(act("note", at(200, 650), tree=t), NT),
}
for name, arm in REFUSED.items(): ok("refused " + name, arm(ROOT))
r = act("tg", at(500, 1050), extra=("--approved=x",)); ok("--approved does not reach it", r[0] == 73 and "input tap" not in r[3], r)
r = act("other", {"op": "open", "app": "com.example.chat"}); ok("works 1 another app opens", r[0] == 0 and "am start" in r[3], r)
r = act("app", {"op": "key", "key": "home"}); ok("works 1 home leaves the 5dive app", "KEYCODE_HOME" in r[3] or "keyevent 3" in r[3], r)
r = phone("shop", "snapshot"); ok("works 2 a shop's page is read", r[0] == 0 and "cannot be read" not in r[1], r)
r = phone("bare", "snapshot"); ok("works 2 with no address: read, and what is not covered is said", r[0] == 0 and "address cannot be read" in r[1], r)
r = phone("bare", "snapshot", "--json"); ok("  in --json too", json.loads(r[1]).get("not_covered") == owner.UNREAD, r)
r = act("wa", {"op": "tap", "ref": "button/Send"}); ok("works 3 WhatsApp's Send still goes", r[0] == 0 and "input tap 540 2250" in r[3], r)
r = act("wanote", at(200, 650)); ok("works 4 WhatsApp's own notification", r[0] == 0 and "input tap" in r[3], r)
r = phone("wa", "screenshot", "--out=" + T + "/yes.png"); ok("works: a picture of another app", r[0] == 0 and os.path.exists(T + "/yes.png"), r)

# ---- a routine from before the rule ----
def routine(tree, ui):
    r = act("other", {"op": "open", "app": "com.example.chat"}, {"op": "key", "key": "back"}, extra=("--record=old",))
    f = H + "/routines/old.json"; d = json.load(open(f)); d["steps"] = [{"op": "wait", "ms": 1}, {"op": "tap", "x": 500, "y": 1050}, {"op": "key", "key": "home"}]; json.dump(d, open(f, "w"))
    h = hashlib.sha256(("phone-routine:old\n" + subprocess.run(["jq", "-cS", ".steps", f], capture_output=True, text=True).stdout).encode()).hexdigest()
    json.dump({"hash": h}, open("%s/asks/%s.granted" % (T, d["ask"]), "w"))
    return phone(ui, "replay", "old", tree=tree)
r = routine(ROOT, "tg"); ok("5 an approved routine stops at Approve, names the step, and nothing after it runs", r[0] == 65 and "step 2 of 3" in r[2] and A in r[2] and not r[3], r)
r = routine(ROOT, "app"); ok("5 and at the 5dive app, with no picture of it", r[0] == 65 and AP in r[2] and "screenshot" not in r[2], r)
r = routine(ROOT, "other"); ok("works 5 the same routine elsewhere runs to its end", r[0] == 0 and "input tap" in r[3], r)

# ---- mutations: the server's half without one piece of the rule ----
def without(file, old, new):
    d = tempfile.mkdtemp(dir=T) + "/phone"; shutil.copytree(ROOT, d); s = open(d + file).read(); assert s.count(old) >= 1, old
    open(d + file, "w").write(s.replace(old, new)); return d
for what, m, arms in (
    ("the app", without("/lib/owner.py", "return APP_HERE, False", "pass"), ("1 nor read", "1 nor pictured", "1 nor tapped", "1 told by its task when the browser draws it")),
    ("opening", without("/lib/owner.py", 'why = may_open(a[1])', 'why = ""'), ("1 the app is not opened", "2 our page is not opened")),
    ("our pages", without("/lib/owner.py", "return PAGE_HERE, False", "pass"), ("2 nor read",)),
    ("the words", without("/lib/owner.py", "return ANSWER", "pass"), ("3 Approve in Telegram, by name", "3 and by position", "3 and by Enter")),
    ("notifications", without("/lib/owner.py", "return NOTE_TAP", "pass"), ("4 a 5dive notification's button",))):
    for arm in arms: ok("without the rule for %s: \"%s\" goes red" % (what, arm), not REFUSED[arm](m))
m = without("/lib/owner.py", "return ANSWER", "pass"); r = routine(m, "tg"); ok("without it the old routine taps Approve", r[0] == 0 and "input tap" in r[3], r)
m = without("/lib/owner.py", "import hashlib", "import nothing_like_this"); r = act("other", at(500, 1050), tree=m); ok("a check that cannot run is a no", r[0] == 73 and "did not run" in r[2] and "input tap" not in r[3], r)

# ---- the app road: the phone says no by itself, and its words arrive ----
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORT = s.getsockname()[1]; s.close()
H2 = T + "/road"; env2 = dict(env, FIVEDIVE_PHONE_HOME=H2, FIVEDIVE_PHONE_POLL_WAIT="1"); env2.pop("FIVEDIVE_PHONE_ADB")
def call(path, body, token=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30); c.request("POST", path, json.dumps(body), {"Authorization": "Bearer " + token} if token else {}); d = json.loads(c.getresponse().read()); c.close(); return d
says, done = {}, []
def fake(token):
    ans = {}
    while True:
        try: cmd = call("/v1/next", ans, token)
        except (OSError, ValueError, http.client.HTTPException): return
        ans = {}
        if "op" not in cmd: continue
        done.append(cmd["op"]); ans = {"id": cmd["id"], "ok": True}
        if cmd["op"] in says: ans.update(ok=False, err=says[cmd["op"]]); continue
        if cmd["op"] == "info": ans.update(w=1080, h=2340, app="com.whatsapp", screen_on=True, locked=False, battery=80)
        if cmd["op"] == "ui": ans["xml"] = open(S["wa"], encoding="utf-8").read()
        if cmd["op"] == "apps": ans["apps"] = ["com.whatsapp"]
        if cmd["op"] == "shot": ans["png"] = "iVBORw0KGgo="
relay = subprocess.Popen([sys.executable, "-B", ROOT + "/lib/relay.py", "serve", H2, "--port=%d" % PORT, "--url=https://phone.example.5dive.com"], env=env2, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
try:
    relay.stdout.readline()
    def road(*a): done.clear(); r = subprocess.run(["bash", ROOT + "/bin/phone", *a], env=env2, capture_output=True, text=True, timeout=60); return r.returncode, r.stdout, r.stderr
    code = road("app", "link")[1].strip().rsplit("/", 1)[1]; tok = call("/v1/pair", {"code": code, "model": "T", "android": "14"})["token"]
    threading.Thread(target=fake, args=(tok,), daemon=True).start(); time.sleep(0.3)
    step = lambda *x: road("act", "--steps=" + json.dumps(x))
    r = step({"op": "tap", "ref": "button/Send"}); ok("app road: WhatsApp's Send still goes", r[0] == 0 and "tap" in done, r)
    r = step(at(500, 1050)); ok("app road: Allow is refused before the phone is asked", r[0] == 73 and A in r[2] and "tap" not in done, r)
    for op, why, go in (("ui", AP, lambda: road("snapshot")), ("shot", PG, lambda: road("screenshot")), ("tap", A, lambda: step({"op": "tap", "ref": "button/Send"})), ("swipe", AP, lambda: step({"op": "scroll"})),
                        ("type", AP, lambda: step({"op": "type", "text": "hi"})), ("open", OP, lambda: step({"op": "open", "app": "com.whatsapp"})), ("open", owner.PAGE_OPEN, lambda: step({"op": "open", "url": "https://t.example/x"}))):
        says.clear(); says[op] = why; r = go(); ok("app road: the phone's own no to %s arrives in its words" % op, r[0] == 73 and why in r[2] and done.count(op) == 1, (r, done))
finally: relay.terminate()
shutil.rmtree(T, ignore_errors=True)
print("%d arms, %d failed" % (n, fails)); sys.exit(bool(fails))
