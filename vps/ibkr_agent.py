#!/opt/lhomme-cle/.venv/bin/python
# IBKR_RULE23_V1 - meme constitution que saxo_policy.py (rule23), sur IB Gateway (port 4001).
# Vente auto: STOP_LOSS prix <= -40%, TAKE_PROFIT net (apres frais) >= +70%, BREAKEVEN symboles listes.
# Alertes Telegram a chaque franchissement de 5%. Ordres reels SEULEMENT si le fichier
# /opt/ibkr/state/ibkr-rule23.enabled existe (sinon mode test). Supprimer ce fichier = arret des ordres.
import json, math, os, re, time, glob, secrets, fcntl
from datetime import datetime, timezone
from pathlib import Path
import requests
from ib_async import IB, MarketOrder, LimitOrder, Stock

PROFIT_PCT = 70
LOSS_PCT = 40
BREAKEVEN_SYMBOLS = {"SMHNN", "XAMB"}
STEP_PCT = 5
ORDER_REF = "LHC23-IB-"
SEC_TYPES = {"STK"}
STATE = Path("/opt/ibkr/state"); STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
ENABLED = STATE / "ibkr-rule23.enabled"
PFILE = STATE / "ibkr-rule23.json"
LOG = STATE / "ibkr-rule23.log"
PERIOD = 60


def telegram():
    tok = chat = None
    files = ["/opt/ibkr/ibkr.env"] + glob.glob("/opt/lhomme-cle/*.env") + glob.glob("/opt/lhomme-cle/.env")
    for f in files:
        try:
            for line in open(f, encoding="utf-8"):
                k, _, v = line.strip().partition("=")
                v = v.strip().strip('"').strip("'")
                ku = k.upper()
                if not tok and "TOKEN" in ku and ("TELEGRAM" in ku or "BOT" in ku or ku == "TOKEN"):
                    tok = v
                if not chat and "CHAT" in ku:
                    chat = v
        except OSError:
            pass
    return tok, chat


TOKEN, CHAT = telegram()


def notify(msg):
    if not (TOKEN and CHAT):
        return log(event="notify_missing", msg=msg[:200])
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                      json={"chat_id": CHAT, "text": "IBKR — " + str(msg)[:3800]}, timeout=15)
    except Exception as e:
        log(event="notify_error", error=type(e).__name__)


def log(**d):
    d["t"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")


def load():
    return json.loads(PFILE.read_text()) if PFILE.exists() else {"alerts": {}}


def save(s):
    tmp = PFILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False)); os.chmod(tmp, 0o600); os.replace(tmp, PFILE)


def crossings(previous, current):
    first = math.floor(min(previous, current) / STEP_PCT)
    last = math.ceil(max(previous, current) / STEP_PCT)
    levels = [i * STEP_PCT for i in range(first, last + 1) if i]
    if current > previous:
        return [p for p in levels if previous < p <= current + 1e-9]
    return [p for p in reversed(levels) if current - 1e-9 <= p < previous]


def trigger(price_change, net_change):
    if price_change <= -LOSS_PCT + 1e-9:
        return "STOP_LOSS"
    if net_change is not None and net_change >= PROFIT_PCT - 1e-9:
        return "TAKE_PROFIT"
    return None


def good(x):
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def exit_fee(ib, contract, qty):
    try:
        st = ib.whatIfOrder(contract, MarketOrder("SELL", qty))
        c = float(st.commission)
        return abs(c) if math.isfinite(c) and c < 1e9 else None
    except Exception:
        return None


def pending(ib, conid):
    return any(t.contract.conId == conid and not t.isDone() for t in ib.openTrades())


def cycle(ib, s):
    live = ENABLED.is_file()
    seen = set()
    for p in ib.portfolio():
        c = p.contract
        if c.secType not in SEC_TYPES or p.position <= 0:
            continue
        uid = str(c.conId); seen.add(uid)
        try:
            c = Stock(conId=c.conId, exchange="SMART")
            ib.qualifyContracts(c)
            tk = ib.reqTickers(c)[0]
            bid = tk.bid
            if not good(bid):
                continue  # marche ferme ou pas de cotation: on ne fait rien
            qty = float(p.position)
            entry = float(p.averageCost)  # IBKR: inclut la commission d'achat
            change = (bid / entry - 1) * 100
            basis = entry * qty
            fee = exit_fee(ib, c, qty)
            net = net_change = None
            if fee is not None:
                net = bid * qty - fee
                net_change = (net / basis - 1) * 100
            why = trigger(change, net_change)
            sym = (c.symbol or "").upper()
            if why is None and net is not None and sym in BREAKEVEN_SYMBOLS and net >= basis:
                why = "BREAKEVEN"
            prev = s["alerts"].get(uid) or {}
            old = prev.get("change", 0) if prev.get("qty") == qty else 0
            lv = crossings(old, change)
            if lv:
                notify(f"{sym}: عبور {'، '.join(f'{v:+g}%' for v in lv)} "
                       f"{'صعودًا' if change > old else 'هبوطًا'}. التغيّر السعري {change:+.2f}%.")
            s["alerts"][uid] = {"qty": qty, "change": change}
            save(s)
            log(event="position_check", sym=sym, q=qty, bid=bid, open=entry, change_pct=round(change, 3),
                net=net, cost=basis, net_pct=net_change, action=why, live=live)
            if not why or pending(ib, c.conId):
                continue
            ref = ORDER_REF + secrets.token_hex(8)
            if why == "TAKE_PROFIT":
                o = LimitOrder("SELL", qty, round(bid, 2))
            else:
                o = MarketOrder("SELL", qty)
            o.orderRef = ref; o.tif = "DAY"; o.outsideRth = False
            if not live:
                notify(f"اختبار (غير مفعّل): كان سيبيع {qty:g} × {sym} — {why}.")
                log(event="dry_order", sym=sym, why=why)
                continue
            t = ib.placeOrder(c, o)
            ib.sleep(3)
            notify(f"أُرسل أمر بيع {qty:g} × {sym} — {why}. رقم الأمر {t.order.orderId}. الحالة {t.orderStatus.status}.")
            log(event="order_submitted", sym=sym, why=why, ref=ref, id=t.order.orderId, status=t.orderStatus.status)
        except Exception as e:
            log(event="watch_skip", uid=uid, error=type(e).__name__, detail=str(e)[:140])
    for uid in set(s["alerts"]) - seen:
        del s["alerts"][uid]
    save(s)


def on_fill(trade, fill):
    if (trade.order.orderRef or "").startswith(ORDER_REF):
        notify(f"تنفّذ: {fill.execution.shares:g} × {trade.contract.symbol} بسعر {fill.execution.avgPrice}.")


def main():
    lock = open(STATE / "agent.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    ib = IB()
    ib.connect("127.0.0.1", 4001, clientId=23, timeout=30)
    ib.execDetailsEvent += on_fill
    notify("الوكيل متصل. الوضع: " + ("تداول حقيقي" if ENABLED.is_file() else "اختبار فقط"))
    s = load()
    while True:
        cycle(ib, s)
        ib.sleep(PERIOD)


if __name__ == "__main__":
    main()
