import asyncio
import ctypes
import io
import json
import os
import re
import socket
import subprocess
import sys
import time
import webbrowser
from collections import deque
from pathlib import Path

from aiohttp import web, WSMsgType

try:
    import vgamepad as vg
    HAVE_PAD = True
except Exception as e:
    HAVE_PAD = False
    print(f"\n!! vgamepad is not available ({e})")
    print("!! Running in print-only mode, no virtual controller.\n")

try:
    import qrcode
    import qrcode.image.svg
    HAVE_QR = True
except Exception:
    HAVE_QR = False

PORT = 8080
DEBUG = False  # keep this False while playing: printing slows the server down
# when packaged as an .exe, the web files are inside the exe and settings go to AppData
FROZEN = getattr(sys, "frozen", False)
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
DATA = (Path(os.environ.get("APPDATA", str(HERE))) / "PocketPad") if FROZEN else HERE
DATA.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = DATA / "settings.json"
SETTINGS = {"max_players": 4, "allow_join": True, "rumble": True, "open_window": True}

players = {}        # phone websocket -> player number
pads = {}           # phone websocket -> virtual controller
info = {}           # phone websocket -> details shown on the dashboard
dash_clients = set()
blocked = {}        # ip -> time until they may rejoin (after a disconnect)
LOG = deque(maxlen=40)
parked = {}         # phone id -> controller kept alive while that phone reconnects
GRACE = 30          # seconds a dropped phone keeps its player slot and controller

if HAVE_PAD:
    B = vg.XUSB_BUTTON
    BUTTON_MAP = {
        "A": B.XUSB_GAMEPAD_A, "B": B.XUSB_GAMEPAD_B,
        "X": B.XUSB_GAMEPAD_X, "Y": B.XUSB_GAMEPAD_Y,
        "LB": B.XUSB_GAMEPAD_LEFT_SHOULDER, "RB": B.XUSB_GAMEPAD_RIGHT_SHOULDER,
        "BACK": B.XUSB_GAMEPAD_BACK, "START": B.XUSB_GAMEPAD_START,
        "HOME": B.XUSB_GAMEPAD_GUIDE,
        "L3": B.XUSB_GAMEPAD_LEFT_THUMB, "R3": B.XUSB_GAMEPAD_RIGHT_THUMB,
        "UP": B.XUSB_GAMEPAD_DPAD_UP, "DOWN": B.XUSB_GAMEPAD_DPAD_DOWN,
        "LEFT": B.XUSB_GAMEPAD_DPAD_LEFT, "RIGHT": B.XUSB_GAMEPAD_DPAD_RIGHT,
    }


# ---------- small helpers ----------
def load_settings():
    try:
        SETTINGS.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass


def save_settings():
    try:
        SETTINGS_FILE.write_text(json.dumps(SETTINGS, indent=2), encoding="utf-8")
    except Exception:
        pass


def log_event(text):
    LOG.appendleft({"t": time.strftime("%H:%M:%S"), "msg": text})
    print(text)


def boost_priority():
    try:
        k32 = ctypes.windll.kernel32
        k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00008000)  # ABOVE_NORMAL
    except Exception:
        pass


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


CODE_ALPHABET = "123456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_MASK = 0x15A5C3D
CODE_RANGES = [(192 << 24 | 168 << 16, 1 << 16), (172 << 24 | 16 << 16, 1 << 20), (10 << 24, 1 << 24)]


def join_code(ip):
    """A short 5-character code that stands for this laptop's address on the local network."""
    try:
        n = int.from_bytes(socket.inet_aton(ip), "big")
    except OSError:
        return ""
    offset = 0
    for base, size in CODE_RANGES:
        if base <= n < base + size:
            v = (offset + n - base) ^ CODE_MASK
            out = ""
            for _ in range(5):
                out = CODE_ALPHABET[v % 32] + out
                v //= 32
            return out
        offset += size
    return ""


def phone_url():
    return f"http://{get_local_ip()}:{PORT}/"


def is_local(request):
    """True when the request comes from this laptop itself."""
    return request.remote in ("127.0.0.1", "::1") or request.remote == get_local_ip()


def device_name(ua):
    m = re.search(r"Android [\d.]+; ([^;)]+)", ua or "")
    if m:
        model = m.group(1).strip()
        return "Android phone" if model in ("", "K") else model
    return "iPhone" if "iPhone" in (ua or "") else "Phone"


def clamp(v):
    return max(-1.0, min(1.0, float(v)))


def apply_input(pad, data):
    kind = data.get("type")
    if kind == "button":
        name, pressed = data["name"], data["pressed"]
        if name == "LT":
            pad.left_trigger_float(value_float=1.0 if pressed else 0.0)
        elif name == "RT":
            pad.right_trigger_float(value_float=1.0 if pressed else 0.0)
        elif name in BUTTON_MAP:
            if pressed:
                pad.press_button(button=BUTTON_MAP[name])
            else:
                pad.release_button(button=BUTTON_MAP[name])
        else:
            return
    elif kind == "stick":
        x, y = clamp(data["x"]), clamp(data["y"])
        if data["name"] == "left":
            pad.left_joystick_float(x_value_float=x, y_value_float=y)
        else:
            pad.right_joystick_float(x_value_float=x, y_value_float=y)
    else:
        return
    pad.update()


# ---------- rumble: game -> phone ----------
async def send_rumble(ws, large, small):
    try:
        if not ws.closed:
            await ws.send_json({"type": "rumble", "large": large, "small": small})
    except Exception:
        pass


def make_rumble_callback(ws, loop, slot):
    last = {"v": None, "t": 0.0}

    def callback(client, target, large_motor, small_motor, led_number, user_data):
        value = (int(large_motor), int(small_motor))
        if value == last["v"]:
            return
        if not SETTINGS["rumble"] and value != (0, 0):
            return
        now = time.monotonic()
        if value != (0, 0) and now - last["t"] < 0.05:
            return
        last["v"], last["t"] = value, now
        if DEBUG:
            print(f"P{slot} rumble: strong={value[0]} light={value[1]}")
        asyncio.run_coroutine_threadsafe(send_rumble(ws, *value), loop)

    return callback


def expire(cid):
    held = parked.pop(cid, None)
    if held:
        log_event(f"Player {held['slot']} left")


def cleanup(ws, keep=True):
    pad = pads.pop(ws, None)
    if pad:
        try:
            pad.unregister_notification()
        except Exception:
            pass
        try:
            pad.reset()
            pad.update()
        except Exception:
            pass
    i = info.pop(ws, {})
    slot = players.pop(ws, None)
    if slot is None:
        return
    cid = i.get("cid")
    if keep and cid and not i.get("kicked"):
        timer = asyncio.get_running_loop().call_later(GRACE, expire, cid)
        parked[cid] = {"slot": slot, "pad": pad, "name": i.get("name"), "timer": timer}
        log_event(f"Player {slot} lost connection, holding the slot for {GRACE}s")
    else:
        log_event(f"Player {slot} left")


# ---------- dashboard data ----------
def build_state():
    now = time.time()
    plist = []
    for ws, slot in players.items():
        i = info.get(ws, {})
        plist.append({
            "slot": slot, "device": i.get("name") or i.get("device", "Phone"),
            "ip": i.get("ip", ""), "rtt": i.get("rtt"), "rate": i.get("rate", 0),
            "since": i.get("since", now),
        })
    plist.sort(key=lambda p: p["slot"])
    return {"type": "state", "players": plist, "settings": SETTINGS, "url": phone_url(),
            "qr": HAVE_QR, "driver": HAVE_PAD, "log": list(LOG), "code": join_code(get_local_ip())}


async def push_state():
    if not dash_clients:
        return
    msg = build_state()
    for c in list(dash_clients):
        try:
            await c.send_json(msg)
        except Exception:
            dash_clients.discard(c)


async def handle_dash(cmd):
    t = cmd.get("type")
    if t == "set":
        key, val = cmd.get("key"), cmd.get("value")
        if key == "max_players":
            SETTINGS[key] = max(1, min(4, int(val)))
        elif key in ("allow_join", "rumble", "open_window"):
            SETTINGS[key] = bool(val)
        else:
            return
        save_settings()
    elif t == "kick":
        for ws, slot in list(players.items()):
            if slot == cmd.get("player"):
                blocked[info[ws]["ip"]] = time.time() + 20
                info[ws]["kicked"] = True
                log_event(f"Player {slot} was disconnected from the dashboard")
                await ws.close()
    elif t == "rumble_test":
        for ws, slot in list(players.items()):
            if slot == cmd.get("player"):
                await send_rumble(ws, 255, 255)
                await asyncio.sleep(0.5)
                await send_rumble(ws, 0, 0)
    await push_state()


# ---------- pages ----------
def page(name):
    r = web.Response(text=(HERE / name).read_text(encoding="utf-8"), content_type="text/html")
    r.headers["Cache-Control"] = "no-store"
    return r


async def index(request):
    # this laptop sees the dashboard, phones see the controller
    return page("dashboard.html" if is_local(request) else "index.html")


async def play(request):
    return page("index.html")


async def qr_svg(request):
    if not (HAVE_QR and is_local(request)):
        return web.Response(status=404)
    img = qrcode.make(phone_url(), image_factory=qrcode.image.svg.SvgPathImage, border=1)
    buf = io.BytesIO()
    img.save(buf)
    return web.Response(body=buf.getvalue(), content_type="image/svg+xml")


async def dash_handler(request):
    if not is_local(request):
        return web.Response(status=403)
    ws = web.WebSocketResponse(heartbeat=10)
    await ws.prepare(request)
    dash_clients.add(ws)
    await ws.send_json(build_state())
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    await handle_dash(json.loads(msg.data))
                except Exception as e:
                    print(f"Dashboard command failed: {e}")
    finally:
        dash_clients.discard(ws)
    return ws


# ---------- phones ----------
async def ws_handler(request):
    ws = web.WebSocketResponse(heartbeat=10, compress=False)
    await ws.prepare(request)

    try:
        sock = request.transport.get_extra_info("socket")
        if sock is not None:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except Exception:
        pass

    for old in list(players):
        if old.closed:
            cleanup(old)

    ip = request.remote
    cid = request.query.get("id", "")[:40]
    # the same phone came back before we noticed the old connection had died
    for old in list(players):
        if cid and info.get(old, {}).get("cid") == cid:
            cleanup(old)
            asyncio.ensure_future(old.close())
    held = parked.pop(cid, None)
    if held:
        held["timer"].cancel()
    if blocked.get(ip, 0) > time.time() or (held is None and (
            not SETTINGS["allow_join"] or len(players) + len(parked) >= SETTINGS["max_players"])):
        try:
            await ws.send_json({"type": "full"})
            await ws.close()
        except Exception:
            pass
        return ws

    used = set(players.values()) | {p["slot"] for p in parked.values()}
    slot = held["slot"] if held else next(i for i in range(1, 5) if i not in used)
    players[ws] = slot
    info[ws] = {"ip": ip, "device": device_name(request.headers.get("User-Agent", "")),
                "since": time.time(), "rtt": None, "rate": 0, "count": 0, "prev": 0,
                "cid": cid, "name": held["name"] if held else None}
    loop = asyncio.get_running_loop()

    try:
        if HAVE_PAD:
            try:
                # reuse the old controller so the game never sees it unplugged
                pad = (held and held["pad"]) or vg.VX360Gamepad()
                try:
                    pad.register_notification(callback_function=make_rumble_callback(ws, loop, slot))
                except Exception as e:
                    print(f"(Rumble not available: {e})")
                pads[ws] = pad
            except Exception as e:
                print(f"Could not create virtual controller: {e}")

        log_event(f"Player {slot} {'reconnected' if held else 'joined'} ({info[ws]['device']})")
        await push_state()
        await ws.send_json({"type": "welcome", "player": slot})

        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                    kind = data.get("type")
                    if kind == "ping":
                        await ws.send_json({"type": "pong", "t": data.get("t")})
                        continue
                    if kind == "name":
                        info[ws]["name"] = re.sub(r"[^\w .'-]", "", str(data.get("name", "")))[:16].strip()
                        continue
                    if kind == "rtt":
                        info[ws]["rtt"] = data.get("ms")
                        continue
                    info[ws]["count"] += 1
                    if DEBUG:
                        print(f"P{slot}: {data}")
                    pad = pads.get(ws)
                    if pad:
                        apply_input(pad, data)
                except Exception as e:
                    print(f"Bad message from P{slot}: {e}")
    except Exception as e:
        print(f"Connection problem with P{slot}: {e}")
    finally:
        cleanup(ws)
        asyncio.ensure_future(push_state())
    return ws


# ---------- background jobs ----------
async def ticker(app):
    async def run():
        while True:
            await asyncio.sleep(1)
            try:
                for i in info.values():
                    i["rate"] = i["count"] - i["prev"]
                    i["prev"] = i["count"]
                for k, until in list(blocked.items()):
                    if until < time.time():
                        del blocked[k]
                await push_state()
            except Exception as e:
                print(f"(ticker: {e})")

    task = asyncio.create_task(run())
    yield
    task.cancel()


def find_browser():
    bases = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LocalAppData")]
    for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
        for base in bases:
            if base and (Path(base) / rel).exists():
                return str(Path(base) / rel)
    return None


def launch_window():
    if not SETTINGS["open_window"]:
        return
    url = f"http://127.0.0.1:{PORT}/"
    try:
        exe = find_browser()
        if exe:
            subprocess.Popen([exe, f"--app={url}", "--window-size=1200,780"])
        else:
            webbrowser.open(url)
    except Exception as e:
        print(f"Could not open the dashboard window: {e}")


async def on_start(app):
    asyncio.get_running_loop().call_later(1.5, launch_window)


async def no_app_config(request):
    return web.Response(text="", content_type="application/javascript")


app = web.Application()
app.router.add_get("/app-config.js", no_app_config)
app.router.add_get("/", index)
app.router.add_get("/play", play)
app.router.add_get("/qr.svg", qr_svg)
app.router.add_get("/dash", dash_handler)
app.router.add_get("/ws", ws_handler)
app.cleanup_ctx.append(ticker)
app.on_startup.append(on_start)

if __name__ == "__main__":
    missing = [n for n in ("index.html", "dashboard.html") if not (HERE / n).exists()]
    if missing:
        print("ERROR: these files must be in the same folder as server.py:", ", ".join(missing))
    else:
        load_settings()
        boost_priority()
        print("\n=== PocketPad Server ===")
        print(f"Phones open:      {phone_url()}")
        print(f"Dashboard window: opens automatically (or visit http://localhost:{PORT})\n")
        web.run_app(app, host="0.0.0.0", port=PORT, print=None)