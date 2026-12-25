#!/usr/bin/env python3
"""Settings > Phone control: `5dive phone app on|off|link|status` and the box-wide link, with
the real bin/phone and relay.py. systemctl, useradd and `5dive route` are stubs: no root here."""
import hashlib, http.client, json, os, re, signal, stat, subprocess, sys, tempfile, threading, time
ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "phone"))
if not os.path.isdir(ROOT): ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins", "phone"))
T = tempfile.mkdtemp(); fails = n = 0
def ok(name, cond, why=""):
    global fails, n
    n += 1; fails += not cond
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else "  << %s" % (why,)))
def put(path, text, mode=0o755):
    with open(path, "w") as f: f.write(text)
    os.chmod(path, mode)

for d in ("bin", "state/plugins/enabled", "state/plugins/cache/1", "state/plugins/cache/2", "home", "run", "sys", "release"): os.makedirs(T + "/" + d)
for v in "12": subprocess.run(["cp", "-r", ROOT + "/bin", ROOT + "/lib", "%s/state/plugins/cache/%s/" % (T, v)], check=True)
LINK = T + "/state/plugins/enabled/phone@5dive-plugins"; os.symlink(T + "/state/plugins/cache/1", LINK)
put(T + "/release/release.json", '{"code": 3}', 0o644); put(T + "/release/5dive-phone.apk", "APK", 0o644)
UNIT, SOCK = T + "/5dive-phone.service", T + "/run/app.sock"
# `route` keeps its rows in a file; the box's address has a path, as the real one does.
put(T + "/bin/5dive", r'''#!/usr/bin/env bash
R=%s/routes; echo "$*" >> %s/route.log
case "$1 $2" in
  "route ls") jq -nc --slurpfile r <(cat "$R" 2>/dev/null) '{ok:true,data:{routes:$r}}' ;;
  "route add") [[ -e %s/noaddr ]] && { echo '{"ok":false,"error":{"message":"this box has no public domain"}}'; exit 1; }
     jq -nc --arg n "$3" --argjson p "${4#--port=}" '{name:$n,port:$p,url:("https://box.example.com" + $n + "/")}' > "$R"; echo '{"ok":true}' ;;
  "route rm") rm -f "$R" ;;
esac''' % (T, T, T))
# restart runs the unit's own ExecStart line, as systemd would; disable ends it.
put(T + "/bin/systemctl", r'''#!/usr/bin/env bash
echo "$*" >> %s/systemctl.log
stop() { [[ -e %s/pid ]] && kill "$(cat %s/pid)" 2>/dev/null; rm -f %s/pid; }
case "$1" in
  restart) stop; $(sed -n 's/^ExecStart=//p' %s) >> %s/relay.log 2>&1 & echo $! > %s/pid ;;
  disable) stop ;;
esac; exit 0''' % (T, T, T, T, UNIT, T, T))
put(T + "/bin/adb", '#!/bin/sh\ncase "$*" in *get-state*) echo device;; *model*) echo Old;; esac\n')
put(T + "/bin/useradd", '#!/bin/sh\necho "$*" >> %s/useradd.log\n' % T)
env = dict(os.environ, PATH=T + "/bin:" + os.environ["PATH"], HOME=T + "/home", STATE_DIR=T + "/state", FIVEDIVE_PHONE_HOME=T + "/home/phone",
           FIVEDIVE_PHONE_SYS_HOME=T + "/sys", FIVEDIVE_PHONE_SYS_SOCK=SOCK, FIVEDIVE_PHONE_UNIT=UNIT, FIVEDIVE_PHONE_RELEASE_DIR=T + "/release",
           FIVEDIVE_PHONE_POLL_WAIT="1", FIVEDIVE_PHONE_UPGRADE_LOOK="0.3", FIVEDIVE_PHONE_TEST_ROOT="1", FIVEDIVE_PHONE_OPEN_WAIT="0",
           FIVEDIVE_PHONE_APPROVAL_DIR=T + "/asks", FIVEDIVE_PHONE_APPROVAL_POLICY=T + "/policy.json")
env.pop("FIVEDIVE_PHONE_ADB", None)
def phone(*a, **e):
    r = subprocess.run(["bash", LINK + "/bin/phone", *a], env=dict(env, **e), capture_output=True, text=True, timeout=40)
    return r.returncode, r.stdout, r.stderr
def js(*a, **e):
    rc, out, err = phone("app", *a, FIVEDIVE_JSON_MODE="1", **e)
    try: return rc, json.loads(out)
    except ValueError: return rc, {"raw": out, "err": err}
PORT = 0
def call(path, body=None, token=None, method="POST", lang=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    h = {"Authorization": "Bearer " + token} if token else {}
    if lang: h["Accept-Language"] = lang
    c.request(method, path, None if method == "GET" else json.dumps(body or {}), h)
    r = c.getresponse(); d = r.read(); c.close()
    return r.status, (json.loads(d) if r.getheader("Content-Type", "").startswith("application/json") else d.decode())
def ask(op):
    r = subprocess.run([sys.executable, ROOT + "/lib/relay.py", "ask", SOCK, op], capture_output=True, text=True); return json.loads(r.stdout)

try:
    ok("off until the owner turns it on", js("status") == (0, {"ok": True, "data": {"on": False}}))
    rc, d = js("on", FIVEDIVE_PHONE_TEST_ROOT="")
    ok("a seat cannot turn it on", os.getuid() == 0 or (rc == 73 and d["error"]["class"] == "owner_only" and not os.path.exists(UNIT)), (rc, d))
    open(T + "/noaddr", "w").close(); rc, d = js("on")
    ok("no web address: says so, and leaves no service", rc == 69 and d["error"]["class"] == "no_address" and not os.path.exists(UNIT), (rc, d))
    os.unlink(T + "/noaddr"); rc, d = js("on")
    ok("on", rc == 0 and d.get("data", {}).get("running") is True and d["data"]["paired"] is False and "pairedAt" not in d["data"], (rc, d))
    unit = open(UNIT).read(); PORT = int(re.search(r"--port=(\d+)", unit)[1])
    ok("the service runs from the plugin's stable link", "python3 " + LINK + "/lib/relay.py" in unit, unit)
    ok("it runs as its own user, shut in", all(x in unit for x in ("User=_5dive-phone", "ProtectSystem=strict", "ProtectHome=yes", "NoNewPrivileges=yes", "CapabilityBoundingSet=\n")))
    r = subprocess.run(["systemd-analyze", "verify", UNIT], capture_output=True, text=True) if os.path.exists("/usr/bin/systemd-analyze") else None
    ok("systemd reads every line of it", r is None or not re.search(r"5dive-phone.service:\d+:", r.stderr), r and r.stderr)
    ok("only this box's group reaches the socket", stat.S_IMODE(os.stat(SOCK).st_mode) == 0o660)
    port = PORT; rc, d = js("on"); PORT = int(re.search(r"--port=(\d+)", open(UNIT).read())[1])
    ok("on twice keeps one address and one port", rc == 0 and PORT == port and open(T + "/route.log").read().count("route add /phone-link") == 2, d)  # the first was refused
    ok("with no phone yet the agent is told what to ask", (lambda r: r[0] == 69 and "Settings > Phone control" in r[2])(phone("snapshot")))
    ok("status --json says not connected", json.loads(phone("status", FIVEDIVE_JSON_MODE="1")[1]) == {"ok": True, "connected": False})

    rc, d = js("link"); link = d["data"]["link"]; code = link.rsplit("/", 1)[1]
    ok("the link is under the box's own address", link.startswith("https://box.example.com/phone-link/c/"), link)
    st, pg = call("/c/" + code, method="GET")
    ok("the page's links work under a path", st == 200 and 'href="../app.apk"' in pg and "u=https%3A%2F%2Fbox.example.com%2Fphone-link&" in pg.replace("&amp;", "&"), pg)
    ru, ar = call("/c/" + code, method="GET", lang="ru-RU,ru;q=0.9")[1], call("/c/" + code, method="GET", lang="ar")[1]
    ok("the page speaks the phone's language", 'lang="ru"' in ru and "Скачать приложение" in ru and 'dir="rtl"' in ar and "Download the app" in call("/c/" + code, method="GET", lang="xx,../en")[1])
    ok("an expired code says so in that language", "истёк" in call("/c/nope", method="GET", lang="ru")[1])
    ok("the app file is served", call("/app.apk", method="GET")[1] == "APK")
    pages = json.load(open(ROOT + "/lib/page.json")); want = set(pages["en"])
    ok("every language has every word", all(set(w) == want and all(w.values()) for w in pages.values()) and len(pages) == 13)
    def keys(l): return set(re.findall(r'<string name="(\w+)">', open(ROOT + "/app/res/values%s/strings.xml" % ("" if l == "en" else "-" + l)).read()))
    ok("the app has the same languages, each complete", all(keys(l) == keys("en") for l in pages))
    rel = json.load(open(ROOT + "/app/release/release.json")); apk = open(ROOT + "/app/release/5dive-phone.apk", "rb").read()
    ok("the shipped app is the one release.json names", hashlib.sha256(apk).hexdigest() == rel["sha256"] and "--version-code %d " % rel["code"] in open(ROOT + "/app/build.sh").read(), rel)
    ok("the Android app never claims to be an aid", "isAccessibilityTool=" not in open(ROOT + "/app/res/xml/service.xml").read())

    tok = call("/v1/pair", {"code": code, "model": "S21", "android": "15", "app": 2})[1]["token"]
    ok("no seat's own folder is written", not os.path.exists(T + "/home/phone/device") and not os.path.exists(T + "/sys/device"))
    ok("the phone learns the newest version", call("/v1/next", {"hello": True, "app": 2}, tok)[1] == {"latest": 3})
    d = js("status")[1]["data"]
    ok("status: connected, and its app has an update", d["paired"] and d["connected"] and d["update"] and d["model"] == "S21", d)
    ok("status says when the phone was connected", abs(d["pairedAt"] - time.time()) < 60, d)
    call("/v1/next", {"hello": True, "app": 3}, tok)
    ok("updated: nothing to offer", js("status")[1]["data"]["update"] is False)
    ok("status never shows a key or a code", tok not in str(js("status")) and code not in str(js("status")))
    run = True
    def fake():
        a = {}
        while run:
            try: s, c = call("/v1/next", a, tok)
            except OSError: time.sleep(0.1); continue
            if s != 200: return
            a = {"id": c["id"], "ok": True, "w": 9, "h": 9, "app": "com.chat", "screen_on": True, "locked": False, "battery": 5, "apps": ["com.chat"]} if "op" in c else {}
    th = threading.Thread(target=fake, daemon=True); th.start(); time.sleep(0.3)
    ok("any seat uses the phone, with nothing set up on it", phone("apps")[1] == "com.chat\n")
    r = phone("disconnect"); ok("a seat cannot drop the owner's phone", r[0] == 73 and js("status")[1]["data"]["paired"], r)
    # Another user on the socket (SO_PEERCRED): asked of the class itself, for want of a second user here.
    sys.path.insert(0, ROOT + "/lib"); sys.dont_write_bytecode = True; import relay
    p = relay.Phone(tempfile.mkdtemp(), "https://x.example.com", None, True)
    ok("a seat can neither link a phone nor forget one", p.ask({"op": "link"}, False) == p.ask({"op": "forget"}, False) == {"ok": False, "err": "owner only"} and p.ask({"op": "link"})["ok"])
    ok("the relay asks the socket who is calling", re.search(r"SO_PEERCRED.*\n.*uid in \(0, os\.getuid\(\)\)", open(ROOT + "/lib/relay.py").read()))
    os.makedirs(T + "/home/phone", exist_ok=True); put(T + "/home/phone/device", "100.64.0.9:5555\n", 0o600)
    ok("a seat with a phone of its own keeps it", "connected: Old" in phone("status")[1] and "100.64.0.9" in phone("status")[1], phone("status"))
    os.unlink(T + "/home/phone/device")

    pid = int(open(T + "/pid").read()); os.symlink(T + "/state/plugins/cache/2", LINK + ".new"); os.replace(LINK + ".new", LINK)
    for _ in range(50):
        try: os.waitpid(pid, os.WNOHANG)
        except OSError: pass
        if not os.path.exists("/proc/%d" % pid) or open("/proc/%d/stat" % pid).read().split()[2] == "Z": break
        time.sleep(0.1)
    ok("an update makes the service leave, for systemd to start the new one", "a new version is here" in open(T + "/relay.log").read())
    subprocess.run([T + "/bin/systemctl", "restart", "5dive-phone"], env=env); time.sleep(0.8)
    ok("the phone is still paired after it", js("status")[1]["data"].get("paired") is True, js("status"))

    rc, d = js("off"); run = False
    ok("off", rc == 0 and d["data"] == {"on": False} and js("status")[1]["data"] == {"on": False}, d)
    ok("off leaves no service, address or key", not os.path.exists(UNIT) and not os.path.exists(T + "/routes") and not os.path.exists(T + "/sys/app.json"))
    js("on"); PORT = int(re.search(r"--port=(\d+)", open(UNIT).read())[1])
    ok("on again: the old phone's key is dead", call("/v1/next", {}, tok)[0] == 401)
    log = open(T + "/relay.log").read()
    ok("the log never holds a code or a key", code not in log and tok not in log)
finally:
    subprocess.run([T + "/bin/systemctl", "disable"], env=env); subprocess.run(["rm", "-rf", T])
print("%d arms, %d failed" % (n, fails)); sys.exit(bool(fails))
