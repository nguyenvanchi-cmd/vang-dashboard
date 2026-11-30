# -*- coding: utf-8 -*-
"""
Cầu nối MT5 → Trạm Vàng (CHỈ ĐỌC).

Chạy trên VPS đang mở MetaTrader 5. Đọc tài khoản, lệnh đang mở, lệnh đã đóng hôm nay,
giá vàng của sàn và giá trị chỉ báo (do EA TramVangChiBao ghi ra), rồi trả về JSON cho trang
Trạm Vàng qua địa chỉ https của Cloudflare Tunnel.

- Không có chức năng đặt, sửa hay đóng lệnh.
- Mọi yêu cầu phải kèm mã khóa (header X-Key). Mã tạo ngẫu nhiên lần chạy đầu, lưu trong config.json.
- Không gửi số tài khoản đầy đủ (chỉ 3 số cuối).

Cách chạy:
    python bridge.py            chạy thật (cần MT5 đang mở và đã đăng nhập)
    python bridge.py --mock     số liệu giả để thử trang, không cần MT5
    thêm --no-tunnel            không mở Cloudflare Tunnel (chỉ dùng trong máy)
"""
import hmac
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(HERE, "config.json")
CONNECT_TXT = os.path.join(HERE, "chuoi_ket_noi.txt")
IND_FILE = "tramvang_ind.json"
VN = timezone(timedelta(hours=7))

MOCK = "--mock" in sys.argv
NO_TUNNEL = "--no-tunnel" in sys.argv


def load_cfg():
    cfg = {}
    if os.path.exists(CFG_PATH):
        with open(CFG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
    changed = False
    defaults = {
        "key": secrets.token_urlsafe(18),
        "port": 8787,
        "symbol": "",  # để trống: tự tìm mã vàng (XAUUSD, XAUUSDm, GOLD...)
        "origins": [
            "https://nguyenvanchi-cmd.github.io",
            "http://localhost:8766",
            "http://127.0.0.1:8766",
        ],
    }
    for k, v in defaults.items():
        if k not in cfg:
            cfg[k] = v
            changed = True
    if changed:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


CFG = load_cfg()
LOCK = threading.Lock()

# ------------------------------------------------------------------ đọc MT5
mt5 = None
if not MOCK:
    try:
        import MetaTrader5 as mt5  # noqa: N813
    except ImportError:
        print("Chưa cài thư viện MetaTrader5. Chạy: python -m pip install MetaTrader5")
        sys.exit(1)

_ready = False
_symbol = None


def ensure_mt5():
    global _ready
    if _ready and mt5.terminal_info() is not None:
        return True
    _ready = bool(mt5.initialize())
    if not _ready:
        print("Chưa kết nối được MT5:", mt5.last_error())
    return _ready


def gold_symbol():
    global _symbol
    if CFG.get("symbol"):
        mt5.symbol_select(CFG["symbol"], True)
        return CFG["symbol"]
    if _symbol:
        return _symbol
    names = [s.name for s in (mt5.symbols_get() or [])]
    pref = [n for n in names if n.upper().startswith("XAUUSD")] or [n for n in names if n.upper().startswith("GOLD")]
    pref.sort(key=len)
    _symbol = pref[0] if pref else None
    if _symbol:
        mt5.symbol_select(_symbol, True)
    return _symbol


def read_indicators():
    info = mt5.terminal_info() if mt5 else None
    if info is None:
        return None
    path = os.path.join(info.data_path, "MQL5", "Files", IND_FILE)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            raw = f.read()
        txt = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
        data = json.loads(txt)
        data["age"] = round(time.time() - os.path.getmtime(path))
        return data
    except (OSError, ValueError):
        return None


def mask(login):
    s = str(login)
    return "•••" + s[-3:] if len(s) > 3 else s


def snapshot():
    if MOCK:
        return mock_snapshot()
    if not ensure_mt5():
        return {"ok": False, "err": "MT5 chưa mở hoặc chưa đăng nhập trên VPS"}
    acc = mt5.account_info()
    if acc is None:
        return {"ok": False, "err": "Không đọc được tài khoản MT5"}
    sym = gold_symbol()
    tick = mt5.symbol_info_tick(sym) if sym else None
    # chênh giờ máy chủ sàn so với UTC (giờ trong MT5 là giờ máy chủ)
    off = round(((tick.time if tick else time.time()) - time.time()) / 3600) * 3600 if tick else 0
    pos = []
    for p in mt5.positions_get() or []:
        pos.append({
            "ticket": p.ticket, "symbol": p.symbol, "type": "buy" if p.type == 0 else "sell",
            "volume": p.volume, "open": p.price_open, "sl": p.sl or None, "tp": p.tp or None,
            "cur": p.price_current, "profit": round(p.profit + p.swap, 2), "time": p.time - off,
            "comment": p.comment or "",
        })
    # lệnh đã đóng từ 0h giờ Việt Nam hôm nay
    day0 = datetime.now(VN).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    deals = mt5.history_deals_get(datetime.now() - timedelta(days=3), datetime.now() + timedelta(days=2)) or []
    closed = []
    for d in deals:
        t = d.time - off
        if t < day0 or d.entry not in (1, 3) or d.type not in (0, 1):  # chỉ lệnh đóng vị thế mua/bán
            continue
        closed.append({
            # deal đóng đi ngược chiều lệnh gốc: deal BÁN (type 1) là đóng lệnh MUA
            "time": t, "symbol": d.symbol, "type": "buy" if d.type == 1 else "sell",
            "volume": d.volume, "price": d.price,
            "profit": round(d.profit + d.commission + d.swap + getattr(d, "fee", 0.0), 2),
        })
    return {
        "ok": True, "t": time.time(),
        "account": {
            "login": mask(acc.login), "server": acc.server, "name": acc.company, "currency": acc.currency,
            "balance": acc.balance, "equity": acc.equity, "margin": acc.margin, "free": acc.margin_free,
            "level": acc.margin_level, "profit": acc.profit, "leverage": acc.leverage,
        },
        "symbol": sym,
        "tick": {"bid": tick.bid, "ask": tick.ask, "time": tick.time - off} if tick else None,
        "positions": pos,
        "today": {"profit": round(sum(x["profit"] for x in closed), 2), "deals": closed[-30:]},
        "indicators": read_indicators(),
    }


_mock = {"px": 3600.0}


def mock_snapshot():
    _mock["px"] += random.gauss(0, 0.4)
    px = round(_mock["px"], 2)
    pos = [
        {"ticket": 1001, "symbol": "XAUUSD", "type": "buy", "volume": 0.10, "open": 3595.20, "sl": 3586.0, "tp": 3612.0, "cur": px},
        {"ticket": 1002, "symbol": "XAUUSD", "type": "sell", "volume": 0.05, "open": 3604.80, "sl": 3611.0, "tp": None, "cur": px},
    ]
    for p in pos:
        p["profit"] = round((p["cur"] - p["open"]) * (1 if p["type"] == "buy" else -1) * p["volume"] * 100, 2)
        p["time"] = time.time() - 3600
        p["comment"] = "giả lập"
    fl = sum(p["profit"] for p in pos)
    now = time.time()
    return {
        "ok": True, "t": now, "mock": True,
        "account": {"login": "•••123", "server": "Demo-Server", "name": "Sàn giả lập", "currency": "USD",
                    "balance": 10000.0, "equity": round(10000 + fl, 2), "margin": 210.5, "free": round(9789.5 + fl, 2),
                    "level": 4750.0, "profit": round(fl, 2), "leverage": 500},
        "symbol": "XAUUSD",
        "tick": {"bid": px, "ask": round(px + 0.25, 2), "time": now},
        "positions": pos,
        "today": {"profit": 48.6, "deals": [
            {"time": now - 7200, "symbol": "XAUUSD", "type": "sell", "volume": 0.1, "price": 3598.1, "profit": 62.4},
            {"time": now - 5400, "symbol": "XAUUSD", "type": "buy", "volume": 0.1, "price": 3601.9, "profit": -13.8},
        ]},
        "indicators": {"t": now, "symbol": "XAUUSD", "tf": "M5", "age": 1, "items": [
            {"name": "Examples\\RSI", "buffers": [{"i": 0, "cur": 55.2, "prev": 53.9, "last": 55.2, "ago": 0}]},
            {"name": "Mũi tên tín hiệu", "buffers": [
                {"i": 0, "cur": None, "prev": None, "last": 3590.5, "ago": 7},
                {"i": 1, "cur": None, "prev": None, "last": None, "ago": None}]},
        ]},
    }


# ------------------------------------------------------------------ máy chủ web
class Handler(BaseHTTPRequestHandler):
    server_version = "TramVangMT5/1.0"

    def _cors(self):
        origin = self.headers.get("Origin", "")
        if origin in CFG["origins"]:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "X-Key")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Private-Network", "true")

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        if path == "/ping":
            return self._send(200, {"ok": True})
        if path != "/api/state":
            return self._send(404, {"ok": False, "err": "không có"})
        if not hmac.compare_digest(self.headers.get("X-Key", ""), CFG["key"]):
            time.sleep(1)  # làm chậm việc dò mã
            return self._send(401, {"ok": False, "err": "Sai mã khóa"})
        try:
            with LOCK:
                data = snapshot()
        except Exception as e:  # noqa: BLE001
            data = {"ok": False, "err": f"Lỗi đọc MT5: {e}"}
        self._send(200, data)

    def log_message(self, fmt, *args):
        if "401" in (fmt % args):
            print(time.strftime("%H:%M:%S"), "Từ chối yêu cầu sai mã khóa")


def start_tunnel(port):
    exe = shutil.which("cloudflared") or next((p for p in [
        r"C:\Program Files (x86)\cloudflared\cloudflared.exe", r"C:\Program Files\cloudflared\cloudflared.exe",
        os.path.join(HERE, "cloudflared.exe")] if os.path.exists(p)), None)
    if not exe:
        print("\nKhông thấy cloudflared. Cài bằng lệnh:  winget install --id Cloudflare.cloudflared")
        print("hoặc tải cloudflared-windows-amd64.exe từ github.com/cloudflare/cloudflared/releases,")
        print("đổi tên thành cloudflared.exe và để cạnh bridge.py. Sau đó chạy lại.\n")
        return
    proc = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")

    def watch():
        for line in proc.stdout:
            m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
            if m:
                s = f"{m.group(0)}#{CFG['key']}"
                with open(CONNECT_TXT, "w", encoding="utf-8") as f:
                    f.write(s + "\n")
                print("\n" + "=" * 70)
                print("CHUỖI KẾT NỐI (dán vào ô Tài khoản MT5 trên trang, GIỮ BÍ MẬT):")
                print(s)
                print(f"(đã lưu vào {CONNECT_TXT})")
                print("=" * 70 + "\n")
        print("Cloudflare Tunnel đã dừng.")
    threading.Thread(target=watch, daemon=True).start()


def main():
    port = int(CFG["port"])
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Cầu nối MT5 → Trạm Vàng đang chạy tại http://127.0.0.1:{port}  ({'GIẢ LẬP' if MOCK else 'MT5 thật'}, chỉ đọc)")
    if not MOCK and ensure_mt5():
        acc = mt5.account_info()
        print("Đã kết nối MT5:", acc.server if acc else "?", "· mã vàng:", gold_symbol())
    if NO_TUNNEL:
        print(f"Chuỗi kết nối trong máy: http://127.0.0.1:{port}#{CFG['key']}")
    else:
        start_tunnel(port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
