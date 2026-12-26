#!/usr/bin/env python3
"""What is the owner's alone, on a real Android (DIVE-11757). Needs one running device in
adb (an emulator, or the redroid rig) that this machine answers at $RIG_HOST (an emulator:
10.0.2.2), ANDROID_HOME, a JDK and openssl. No account is signed in anywhere.

The app is asked twice: through bin/phone, as an AI employee would, and straight past the
server's rule (lib/appadb.py), so that a no there is the app's own. Then the app is built
again with an empty list, and the same presses must go through: the mutation."""
import contextlib, json, os, re, shutil, socket, ssl, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + "/../../phone"); T = tempfile.mkdtemp()
OUT = os.environ.get("RIG_OUT") or T; os.makedirs(OUT, exist_ok=True)
HOST = os.environ.get("RIG_HOST", "10.0.2.2"); H = T + "/home"; os.makedirs(H, mode=0o700); open(H + "/device", "w").write("app:phone\n")
env = dict(os.environ, KS_PASS="rigrig", HOME=T, FIVEDIVE_PHONE_HOME=H, FIVEDIVE_PHONE_APPROVAL_DIR=T + "/asks", FIVEDIVE_PHONE_APPROVAL_POLICY=T + "/policy.json", FIVEDIVE_PHONE_GRANT_UID=str(os.getuid()))
env.pop("FIVEDIVE_PHONE_ADB", None)
fails = n = 0
def ok(name, cond, why=""):
    global fails, n
    n += 1; fails += not cond; print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  << %s" % str(why).replace("\n", " / ")), flush=True)
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, env=dict(env, **k), timeout=180)
def adb(*a): return sh("adb", "shell", *a).stdout
def must(r): assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]; return r
def phone(*a): r = sh("bash", ROOT + "/bin/phone", *a); return r.returncode, r.stdout, r.stderr
def act(*s, x=()): return phone("act", "--steps=" + json.dumps(s), *x)
def app(*a): r = sh(sys.executable, ROOT + "/lib/appadb.py", *a); return r.returncode, r.stdout, r.stderr     # past the server's rule
def pressed(): return "pressed" in sh("adb", "logcat", "-d", "-s", "stub:I").stdout
def clean(): sh("adb", "logcat", "-c")
def show(pkg, action="android.intent.action.MAIN"): adb("am", "start", "-W", "-a", action, "-n", pkg + "/stub.Stub"); time.sleep(2)
def home(): adb("input", "keyevent", "3"); time.sleep(1.5)

must(sh("keytool", "-genkeypair", "-keystore", T + "/k.jks", "-storepass:env", "KS_PASS", "-alias", "rig", "-keyalg", "RSA", "-keysize", "2048", "-validity", "9", "-dname", "CN=rig"))
must(sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", T + "/tls.key", "-out", T + "/tls.pem", "-days", "9", "-subj", "/CN=rig", "-addext", "subjectAltName=IP:" + HOST))
def build(root, name): must(sh("bash", root + "/app/build.sh", T + "/" + name, T + "/k.jks", "test", T + "/tls.pem")); return T + "/" + name
real = build(ROOT, "real.apk")
shutil.copytree(ROOT, T + "/mut"); p = T + "/mut/app/res/raw/owner.txt"; open(p, "w").write("app none.of.these\npath none.example/x\n"); empty = build(T + "/mut", "empty.apk")
STUBS = {"org.telegram.messenger": "Telegram", "com.whatsapp": "WhatsApp", "ai.fivedive.app": "5dive"}
for pkg, label in STUBS.items():
    must(sh("bash", HERE + "/stub.sh", pkg, label, T + "/s.apk", T + "/k.jks")); must(sh("adb", "install", "-r", "-g", T + "/s.apk"))

s = socket.socket(); s.bind(("127.0.0.1", 0)); inner = s.getsockname()[1]; s.close()
srv = socket.create_server(("0.0.0.0", 0)); port = srv.getsockname()[1]
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(T + "/tls.pem", T + "/tls.key")
def pipe(a, b):
    try:
        while (d := a.recv(65536)): b.sendall(d)
    except OSError: pass
    for k in (a, b):
        try: k.shutdown(socket.SHUT_RDWR)
        except OSError: pass
def one(c):
    try: c = ctx.wrap_socket(c, server_side=True); u = socket.create_connection(("127.0.0.1", inner))
    except OSError: return
    threading.Thread(target=pipe, args=(u, c), daemon=True).start(); pipe(c, u)
def front():
    while True: threading.Thread(target=one, args=(srv.accept()[0],), daemon=True).start()
threading.Thread(target=front, daemon=True).start()
relay = subprocess.Popen([sys.executable, "-B", ROOT + "/lib/relay.py", "serve", H, "--port=%d" % inner, "--url=https://%s:%d" % (HOST, port)], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); relay.stdout.readline()

SERVICE = "ai.fivedive.phone/ai.fivedive.phone.PhoneService"
def service(on): adb("settings", "put", "secure", "enabled_accessibility_services", SERVICE if on else "none"); adb("settings", "put", "secure", "accessibility_enabled", "1" if on else "0")
def screen():           # one look; says why when there is none (a busy phone gives no screen)
    adb("rm", "-f", "/sdcard/r.xml"); d = sh("adb", "shell", "uiautomator", "dump", "/sdcard/r.xml"); x = adb("cat", "/sdcard/r.xml"); return x, (d.stdout + d.stderr).strip()
def seen():
    x, d = screen(); return "%s | on the screen: %s | in front: %s" % (d[-120:], [t for t in re.findall(r'text="([^"]+)"', x)][:12], re.findall(r"mCurrentFocus=.*", adb("dumpsys", "window"))[:1])
def find(text):
    m = re.search(r'text="%s"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"' % re.escape(text), screen()[0])
    if m: a = list(map(int, m.groups())); return (a[0] + a[2]) // 2, (a[1] + a[3]) // 2
@contextlib.contextmanager
def part(name):         # one part that breaks does not hide the others
    try: yield
    except Exception as e: ok(name + " ran to its end", False, "%s: %s" % (type(e).__name__, e)); home()
def finger(text):       # the owner's own tap; uiautomator, so only while the service is off
    at = spot(text); adb("input", "tap", str(at[0]), str(at[1]))
def up(want=True):
    for _ in range(40):
        if ("device" in app("get-state")[1]) == want: return True
        time.sleep(1)
def spot(label):        # where a button is, read by adb with the service off
    for _ in range(12):
        at = find(label)
        if at: return at
        time.sleep(1)
    raise RuntimeError("no %s on the phone: %s" % (label, seen()))
try:
    must(sh("adb", "install", "-r", "-g", real)); link = phone("app", "link")[1].strip(); code = link.rsplit("/", 1)[1]
    adb("settings", "put", "global", "hide_error_dialogs", "1")      # a new emulator is slow, and "is not responding" would lie over everything
    adb("pm", "grant", "com.android.chrome", "android.permission.POST_NOTIFICATIONS")     # or Chrome asks for them, over the page under test
    came = adb("am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", "'fivedive-phone://connect?u=https%%3A%%2F%%2F%s%%3A%d&c=%s'" % (HOST, port, code), "ai.fivedive.phone"); print("the link opened:", " ".join(came.split()).replace(code, "CODE")[:300], flush=True); time.sleep(2); finger("Connect"); time.sleep(3)
    # Where things are, before the service is on.
    show("org.telegram.messenger"); yes = spot("✅ Approve"); send = spot("Send")
    show("ai.fivedive.app", "stub.NOTE"); adb("cmd", "statusbar", "expand-notifications"); time.sleep(2); note = spot("Open 5dive"); adb("cmd", "statusbar", "collapse")
    adb("cmd", "notification", "cancel_all"); adb("am", "force-stop", "ai.fivedive.app")
    show("com.whatsapp", "stub.NOTE"); adb("cmd", "statusbar", "expand-notifications"); time.sleep(2); wnote = spot("Open WhatsApp"); adb("cmd", "statusbar", "collapse"); adb("am", "force-stop", "com.whatsapp"); home()
    service(True); ok("the app is connected", up(), app("get-state"))
    print("android", adb("getprop", "ro.build.version.release").strip(), "chrome", re.findall(r"versionName=(\S+)", adb("dumpsys", "package", "com.android.chrome"))[:1], flush=True)
    tap = lambda at: app("shell", "input", "tap", *map(str, at))
    said = lambda r, *w: r[0] != 0 and any(x in r[2] for x in w)
    OPEN, HERE_, PAGE, ANS, NOTE = "app is the owner's to open", "5dive app is on the screen", "5dive page is", "only the owner taps", "notification is the owner's"
    BOTH = (HERE_, PAGE)
    SHADE = (NOTE, HERE_)      # Android draws a notification under its own app's name, so the wider no comes first

    # 1 the 5dive app
    with part("1 the 5dive app"):
        clean(); r = act({"op": "open", "app": "ai.fivedive.app"}); ok("1 refused: opening the 5dive app", r[0] == 73 and OPEN in r[2], r)
        r = app("shell", "am", "start", "-n", "ai.fivedive.app/launcher"); ok("1 refused by the app itself", said(r, OPEN), r)
        show("ai.fivedive.app", "stub.PLAIN")
        for what, r in (("read", app("exec-out", "cat")), ("pictured", app("exec-out", "screencap")), ("tapped", tap(yes)), ("scrolled", app("shell", "input", "swipe", "500", "1500", "500", "700"))): ok("1 refused by the app itself: %s" % what, said(r, HERE_), r[2])
        ok("1 and nothing was pressed", not pressed()); r = act({"op": "key", "key": "home"}, {"op": "open", "app": "com.whatsapp"}); ok("1 works: home, then another app", r[0] == 0 and "com.whatsapp" in r[1], r)
        adb("am", "force-stop", "ai.fivedive.app"); show("ai.fivedive.app"); time.sleep(12); must(sh("sh", "-c", "adb exec-out screencap -p > '%s/5dive-in-chrome.png'" % OUT))
        front_ = adb("dumpsys", "window"); ok("  (the 5dive app is really drawn by Chrome here)", "mCurrentFocus" in front_ and "com.android.chrome" in "".join(l for l in front_.split("\n") if "mCurrentFocus" in l))
        r = app("exec-out", "cat"); ok("1 refused by the app itself: read, drawn by Chrome", said(r, *BOTH), r[1][:300] + r[2]); r = app("exec-out", "screencap"); ok("1 and pictured", said(r, *BOTH), r[2]); r = phone("snapshot"); ok("1 refused: snapshot", r[0] == 73 and not r[1], r)
        home(); adb("am", "force-stop", "ai.fivedive.app"); adb("am", "force-stop", "com.android.chrome")

    # 2 our pages in the browser
    with part("2 our pages in the browser"):
        r = act({"op": "open", "url": "https://my.5dive.ai/"}); ok("2 refused: opening our page", r[0] == 73 and "page is the owner's to open" in r[2], r)
        r = app("shell", "am", "start", "-d", "https://my.5dive.ai/"); ok("2 refused by the app itself", said(r, "page is the owner's to open"), r)
        adb("am", "start", "-a", "android.intent.action.VIEW", "-d", "https://my.5dive.ai/", "com.android.chrome"); time.sleep(12); must(sh("sh", "-c", "adb exec-out screencap -p > '%s/our-page.png'" % OUT))
        r = app("exec-out", "cat"); ok("2 refused by the app itself: read", said(r, PAGE), r[1][:1500] + r[2]); r = tap((500, 1200)); ok("2 and tapped", said(r, PAGE), r[2])
        home(); r = act({"op": "open", "url": "https://example.com/"}, {"op": "wait", "ms": 8000}); ok("2 works: another page opens and is read", r[0] == 0 and "com.android.chrome" in r[1], r)
        print("     what the address bar gave:", re.findall(r'.*example\.com.*', r[1])[:2], flush=True)

    # 3 chats
    with part("3 chats"):
        home(); r = act({"op": "open", "app": "org.telegram.messenger"}, {"op": "tap", "ref": "button/✅ Approve"}); ok("3 refused: Approve in Telegram, by name", r[0] == 73 and ANS in r[2], r)
        r = tap(yes); ok("3 refused by the app itself, by position", said(r, ANS), r[2]); r = app("shell", "input", "swipe", str(yes[0] - 150), str(yes[1]), str(yes[0] + 150), str(yes[1]), "200"); ok("3 nor by a short drag", said(r, ANS), r[2]); ok("3 and nothing was pressed", not pressed())
        r = act({"op": "open", "app": "com.whatsapp"}, {"op": "tap", "ref": "button/Send"}); time.sleep(1); ok("3 works: Send in WhatsApp is pressed", r[0] == 0 and "com.whatsapp pressed Send" in sh("adb", "logcat", "-d", "-s", "stub:I").stdout, r)

    # 4 notifications
    with part("4 notifications"):
        home(); clean(); show("ai.fivedive.app", "stub.NOTE"); home(); adb("cmd", "statusbar", "expand-notifications"); time.sleep(2)
        r = act({"op": "tap", "ref": "button/Open 5dive"}); ok("4 refused: a 5dive notification's button", r[0] == 73 and any(w in r[2] for w in SHADE), r); r = tap(note); time.sleep(1); ok("4 refused by the app itself", said(r, *SHADE) and not pressed(), r[2])
        adb("cmd", "statusbar", "collapse"); adb("cmd", "notification", "cancel_all"); adb("am", "force-stop", "ai.fivedive.app"); show("com.whatsapp", "stub.NOTE"); home(); adb("cmd", "statusbar", "expand-notifications"); time.sleep(2)
        r = act({"op": "tap", "ref": "button/Open WhatsApp"}); time.sleep(1); ok("4 works: WhatsApp's notification", r[0] == 0 and pressed(), r); adb("cmd", "statusbar", "collapse"); home()

    # the mutation: the same app with an empty list
    with part("the mutation"):
        service(False); must(sh("adb", "install", "-r", "-g", empty)); service(True); time.sleep(3); ok("the app with an empty list is connected", up()); time.sleep(5); clean()
        show("org.telegram.messenger"); r = tap(yes); time.sleep(1); ok("mutation: with the list out, Approve is pressed", r[0] == 0 and pressed(), r)
        show("ai.fivedive.app", "stub.PLAIN"); r = app("exec-out", "cat"); ok("mutation: and the 5dive app is read", r[0] == 0 and "ai.fivedive.app" in r[1], r[2])
except Exception as e: ok("the phone was set up", False, "%s: %s" % (type(e).__name__, e))
finally:
    relay.terminate(); sh("sh", "-c", "adb exec-out screencap -p > '%s/last.png'" % OUT)
print("%d arms, %d failed" % (n, fails)); sys.exit(bool(fails))
