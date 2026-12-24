#!/usr/bin/env python3
"""
Fetch live A-share ETF option chain data from:
  - Eastmoney slist API: contract list (codes, strikes)
  - Sina hq API:        bid/ask/OI/volume + Greeks per contract

Writes per-underlying JSON to data/<symbol>.json for the frontend to read.

Sina CON_OP_<code> field positions (51 fields):
  [1]=bid, [2]=last, [3]=ask, [5]=OI, [7]=strike,
  [32]=quoteTime, [37]=name, [41]=volume,
  [45]=type(P/C), [46]=expiryDate(YYYY-MM-DD), [47]=daysToExpiry

Sina CON_SO_<code> field positions (17 fields):
  [5]=delta, [6]=gamma, [7]=theta, [8]=vega
"""
import json, re, sys, time, math, os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data"

# Beijing time
BJ = timezone(timedelta(hours=8))

UNDERLYINGS = [
    {"code": "510050", "secid": "1.510050", "name": "上证50ETF华夏",       "short": "50ETF"},
    {"code": "510300", "secid": "1.510300", "name": "沪深300ETF华泰柏瑞",   "short": "300ETF沪"},
    {"code": "510500", "secid": "1.510500", "name": "中证500ETF南方",       "short": "500ETF沪"},
    {"code": "588000", "secid": "1.588000", "name": "科创50ETF华夏",        "short": "科创50华夏"},
    {"code": "588080", "secid": "1.588080", "name": "科创50ETF易方达",      "short": "科创50易"},
    {"code": "159901", "secid": "0.159901", "name": "深证100ETF易方达",     "short": "深100ETF"},
    {"code": "159915", "secid": "0.159915", "name": "创业板ETF易方达",       "short": "创业板ETF"},
    {"code": "159919", "secid": "0.159919", "name": "沪深300ETF嘉实",       "short": "300ETF深"},
    {"code": "159922", "secid": "0.159922", "name": "中证500ETF嘉实",       "short": "500ETF深"},
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
SINA_HEADERS = {"User-Agent": UA, "Referer": "https://finance.sina.com.cn"}
EM_HEADERS = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}

RISK_FREE_RATE = 0.018  # 1Y CGB approx


# ─── Black-Scholes IV (bisection) ──────────────────────────
def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_price(S, K, T, r, sigma, is_put):
    if T <= 0 or sigma <= 0:
        return max(K - S, 0) if is_put else max(S - K, 0)
    sqrt_t = math.sqrt(T)
    d1 = (math.log(S / K) + (r + sigma * sigma / 2) * T) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    if is_put:
        return K * math.exp(-r * T) * norm_cdf(-d2) - S * norm_cdf(-d1)
    return S * norm_cdf(d1) - K * math.exp(-r * T) * norm_cdf(d2)


def implied_vol(market, S, K, T, r, is_put):
    if not (market > 0 and S > 0 and K > 0 and T > 0):
        return None
    intrinsic = max(K - S, 0) if is_put else max(S - K, 0)
    if market < intrinsic - 0.001:
        return None
    lo, hi = 0.001, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        p = bs_price(S, K, T, r, mid, is_put)
        if abs(p - market) < 1e-5:
            return mid
        if p < market:
            lo = mid
        else:
            hi = mid
    iv = (lo + hi) / 2
    if iv < 0.005 or iv > 4.99:
        return None
    return iv


# ─── Fetch contract chain from Eastmoney ───────────────────
def fetch_chain(secid, spt):
    """spt=9 calls, spt=10 puts. Returns list of contract codes/names/strikes."""
    url = (
        f"https://push2.eastmoney.com/api/qt/slist/get"
        f"?secid={secid}&pi=0&pz=400&po=0&spt={spt}&fltt=2&invt=2"
        f"&fid=f161&fields=f12,f14,f161,f250,f334&_={int(time.time() * 1000)}"
    )
    req = urllib.request.Request(url, headers=EM_HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        j = json.loads(resp.read())
    diff = (j.get("data") or {}).get("diff") or {}
    out = []
    for _, v in diff.items():
        code = v.get("f12")
        if not code:
            continue
        out.append({
            "code": code,
            "name": v.get("f14"),
            "strike": v.get("f161"),
            "moneyness": v.get("f250"),
            "underlying_px": v.get("f334"),
        })
    return out


# ─── Fetch live quotes + greeks from Sina ──────────────────
SINA_OP_RE = re.compile(r'hq_str_CON_OP_(\d+)="([^"]+)"')
SINA_SO_RE = re.compile(r'hq_str_CON_SO_(\d+)="([^"]+)"')


def fetch_sina_batch(codes):
    """Batch fetch CON_OP and CON_SO for multiple contracts."""
    syms = []
    for c in codes:
        syms.append(f"CON_OP_{c}")
        syms.append(f"CON_SO_{c}")
    # Sina rejects very long URLs; chunk by 80 contracts (160 syms) per request
    out_op = {}
    out_so = {}
    CHUNK = 80
    for i in range(0, len(codes), CHUNK):
        sub = syms[i * 2 : (i + CHUNK) * 2]
        url = "https://hq.sinajs.cn/list=" + ",".join(sub)
        req = urllib.request.Request(url, headers=SINA_HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                text = resp.read().decode("gbk", errors="replace")
        except Exception as e:
            print(f"  sina batch chunk {i} ERR: {e}")
            continue
        for m in SINA_OP_RE.finditer(text):
            out_op[m.group(1)] = m.group(2).split(",")
        for m in SINA_SO_RE.finditer(text):
            out_so[m.group(1)] = m.group(2).split(",")
    return out_op, out_so


def parse_op(parts):
    """Parse CON_OP_<code> response."""
    try:
        return {
            "bidSize": int(parts[0]) if parts[0] else 0,
            "bid":     float(parts[1]) if parts[1] else 0,
            "last":    float(parts[2]) if parts[2] else 0,
            "ask":     float(parts[3]) if parts[3] else 0,
            "askSize": int(parts[4]) if parts[4] else 0,
            "openInterest": int(parts[5]) if parts[5] else 0,
            "changePct":   float(parts[6]) if parts[6] else 0,
            "strike":  float(parts[7]) if parts[7] else 0,
            "prevSettle": float(parts[8]) if parts[8] else 0,
            "prevClose":  float(parts[9]) if parts[9] else 0,
            "open":    float(parts[10]) if parts[10] else 0,
            "change":  float(parts[11]) if parts[11] else 0,
            "quoteTime": parts[32] if len(parts) > 32 else "",
            "underlyingCode": parts[36] if len(parts) > 36 else "",
            "name":    parts[37] if len(parts) > 37 else "",
            "amplitude": float(parts[38]) if len(parts) > 38 and parts[38] else 0,
            "high":    float(parts[39]) if len(parts) > 39 and parts[39] else 0,
            "low":     float(parts[40]) if len(parts) > 40 and parts[40] else 0,
            "volume":  int(parts[41]) if len(parts) > 41 and parts[41] else 0,
            "amount":  float(parts[42]) if len(parts) > 42 and parts[42] else 0,
            "optType": parts[45] if len(parts) > 45 else "",   # P/C
            "expiry":  parts[46] if len(parts) > 46 else "",   # YYYY-MM-DD
            "days":    int(parts[47]) if len(parts) > 47 and parts[47] else 0,
        }
    except (ValueError, IndexError) as e:
        return None


def parse_so(parts):
    """Parse CON_SO_<code> response: Greeks."""
    try:
        def f(i):
            # Sina sometimes returns "nan"; NaN is invalid JSON and breaks the
            # browser's JSON.parse for the whole file.
            if i < len(parts) and parts[i]:
                try:
                    v = float(parts[i])
                    return v if math.isfinite(v) else None
                except: return None
            return None
        return {
            "delta": f(5),
            "gamma": f(6),
            "theta": f(7),
            "vega":  f(8),
            # field 9 unreliable as IV — we self-compute
        }
    except Exception:
        return None


# ─── Fetch underlying ETF spot ─────────────────────────────
def fetch_underlying_spot(code):
    """Sina: var hq_str_sz159901='...,price,...,...'"""
    prefix = "sh" if code.startswith("5") else "sz"
    url = f"https://hq.sinajs.cn/list={prefix}{code}"
    req = urllib.request.Request(url, headers=SINA_HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        text = resp.read().decode("gbk", errors="replace")
    m = re.search(r'"([^"]+)"', text)
    if not m:
        return None
    parts = m.group(1).split(",")
    # ETF format: name,open,prevclose,now,high,low,...,date,time
    if len(parts) < 4:
        return None
    try:
        return {
            "price": float(parts[3]),
            "prevClose": float(parts[2]),
            "open": float(parts[1]),
            "high": float(parts[4]) if len(parts) > 4 else 0,
            "low":  float(parts[5]) if len(parts) > 5 else 0,
            "name": parts[0],
        }
    except (ValueError, IndexError):
        return None


# ─── Main per-underlying scrape ────────────────────────────
def scrape_underlying(under):
    print(f"\n── {under['code']} {under['name']} ──")

    # 1. Chain
    try:
        calls = fetch_chain(under["secid"], 9)
        puts  = fetch_chain(under["secid"], 10)
    except Exception as e:
        print(f"  chain ERR: {e}")
        return None
    contracts = calls + puts
    print(f"  chain: {len(calls)} calls, {len(puts)} puts ({len(contracts)} total)")
    if not contracts:
        return None

    # 2. Sina batch quote + greeks
    codes = [c["code"] for c in contracts]
    op_data, so_data = fetch_sina_batch(codes)
    print(f"  sina: {len(op_data)} OP quotes, {len(so_data)} SO greeks")

    # 3. Underlying spot
    spot = fetch_underlying_spot(under["code"])
    if spot:
        print(f"  spot: {spot['price']} ({spot['name']})")
    else:
        print("  spot fetch failed")
        spot = {"price": 0, "name": under["name"]}

    S = spot["price"]

    # 4. Compose contract list with computed IV
    result = []
    for c in contracts:
        op = op_data.get(c["code"])
        so = so_data.get(c["code"])
        if not op:
            continue  # No quote — skip
        parsed_op = parse_op(op)
        if not parsed_op:
            continue
        parsed_so = parse_so(so) if so else None

        # Determine optType: prefer Sina's field
        opt_type = parsed_op.get("optType") or ""
        is_put = (opt_type == "P") or ("沽" in (parsed_op.get("name") or ""))

        # Compute IV using BS (use mid if both sides, else last)
        bid = parsed_op["bid"]; ask = parsed_op["ask"]; last = parsed_op["last"]
        iv_input_px = (bid + ask) / 2 if (bid > 0 and ask > 0) else (last if last > 0 else None)
        days = parsed_op["days"]
        iv = None
        if iv_input_px and days > 0 and S > 0:
            iv = implied_vol(iv_input_px, S, parsed_op["strike"], days / 365, RISK_FREE_RATE, is_put)

        # Liquidity flag: illiquid if bid or ask is 0
        illiq = (bid <= 0 or ask <= 0)

        result.append({
            "code": c["code"],
            "name": parsed_op["name"] or c["name"],
            "strike": parsed_op["strike"] or c["strike"],
            "type": "P" if is_put else "C",
            "expiry": parsed_op["expiry"],
            "days": days,
            "bid": bid, "ask": ask, "last": last,
            "bidSize": parsed_op["bidSize"],
            "askSize": parsed_op["askSize"],
            "volume": parsed_op["volume"],
            "openInterest": parsed_op["openInterest"],
            "changePct": parsed_op["changePct"],
            "high": parsed_op["high"], "low": parsed_op["low"],
            "iv": round(iv, 4) if iv is not None else None,
            "delta": parsed_so["delta"] if parsed_so else None,
            "gamma": parsed_so["gamma"] if parsed_so else None,
            "theta": parsed_so["theta"] if parsed_so else None,
            "vega":  parsed_so["vega"] if parsed_so else None,
            "illiq": illiq,
            "quoteTime": parsed_op["quoteTime"],
        })

    n_puts = sum(1 for r in result if r["type"] == "P")
    n_calls = sum(1 for r in result if r["type"] == "C")
    n_iv_ok = sum(1 for r in result if r["iv"] is not None)
    n_illiq = sum(1 for r in result if r["illiq"])
    print(f"  composed: {n_calls} calls, {n_puts} puts, IV ok {n_iv_ok}, illiq {n_illiq}")

    return {
        "_meta": {
            "underlying": under,
            "spot": spot,
            "updated": datetime.now(BJ).isoformat(timespec="seconds"),
            "riskFree": RISK_FREE_RATE,
            "counts": {
                "total": len(result),
                "calls": n_calls,
                "puts":  n_puts,
                "iv_computed": n_iv_ok,
                "illiquid": n_illiq,
            },
        },
        "contracts": result,
    }


# ─── Historical IV tracking ────────────────────────────────
# 每个交易日为每只 ETF 的每个到期月份保存 ATM put/call IV 快照
# 用于 IV 历史百分位 / 30D 均值对比
HISTORY_DIR = ROOT / "data" / "history"
HISTORY_KEEP_DAYS = 365


def compute_atm_iv_per_expiry(contracts, spot):
    """For each unique expiry month, find ATM put/call IV. Returns:
    {"2026-06": {"put": 0.154, "call": 0.148, "days": 19}, ...}
    """
    from collections import defaultdict
    by_exp = defaultdict(lambda: {"puts": [], "calls": []})
    for c in contracts:
        if c.get("iv") is None or c.get("illiq") or not c.get("expiry"):
            continue
        key = c["expiry"][:7]
        if c["type"] == "P":
            by_exp[key]["puts"].append(c)
        elif c["type"] == "C":
            by_exp[key]["calls"].append(c)

    result = {}
    for key, groups in by_exp.items():
        puts = sorted(groups["puts"], key=lambda c: abs(c["strike"] - spot))
        calls = sorted(groups["calls"], key=lambda c: abs(c["strike"] - spot))
        atm_put = puts[0] if puts else None
        atm_call = calls[0] if calls else None
        result[key] = {
            "put":  atm_put["iv"] if atm_put else None,
            "call": atm_call["iv"] if atm_call else None,
            "days": (atm_put or atm_call)["days"] if (atm_put or atm_call) else None,
        }
    return result


def trade_date_of(contracts):
    """Trading date the quotes belong to (max quoteTime date). Robust to
    weekend / overnight / holiday runs, which would otherwise log stale data
    under a non-trading date."""
    ds = [c.get("quoteTime", "")[:10] for c in contracts if c.get("quoteTime")]
    ds = [d for d in ds if re.match(r"\d{4}-\d{2}-\d{2}$", d)]
    if ds:
        return max(ds)
    d = datetime.now(BJ).date()
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.isoformat()


def constant_maturity_series(hist, min_days=15):
    """Per date, ATM IV of the nearest expiry with >= min_days left.
    Returns [[date, put_iv, call_iv], ...] ascending."""
    out = []
    for d in sorted(hist):
        snap = hist[d] or {}
        cands = [v for v in snap.values() if v and (v.get("days") or 0) >= min_days]
        if not cands:
            continue
        v = min(cands, key=lambda x: x["days"])
        out.append([d, v.get("put"), v.get("call")])
    return out


def update_history(under_code, atm_iv_today, today_str):
    """Append today's snapshot to history file. Keep last N days."""
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    hist_path = HISTORY_DIR / f"{under_code}.json"
    if hist_path.exists():
        try:
            hist = json.loads(hist_path.read_text(encoding="utf-8"))
        except Exception:
            hist = {}
    else:
        hist = {}
    # Overwrite/insert today; drop weekend keys written by stale runs
    hist[today_str] = atm_iv_today
    for k in list(hist.keys()):
        try:
            if datetime.strptime(k, "%Y-%m-%d").weekday() >= 5:
                hist.pop(k)
        except Exception:
            hist.pop(k, None)
    # Keep only last HISTORY_KEEP_DAYS dates
    keys_sorted = sorted(hist.keys(), reverse=True)
    if len(keys_sorted) > HISTORY_KEEP_DAYS:
        for old_key in keys_sorted[HISTORY_KEEP_DAYS:]:
            hist.pop(old_key, None)
    hist_path.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return hist


def compute_iv_stats(hist, expiry_key, opt_type, days=30, today_str=None):
    """Given history dict, expiry month key (YYYY-MM), opt_type ('put'/'call'),
    return {avg, min, max, percentile, count} over last N days."""
    today = datetime.strptime(today_str, "%Y-%m-%d").date() if today_str else datetime.now(BJ).date()
    cutoff = today - timedelta(days=days)
    vals = []
    for date_str, snap in hist.items():
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
        except Exception:
            continue
        if d < cutoff:
            continue
        ex = snap.get(expiry_key)
        if not ex:
            continue
        v = ex.get(opt_type)
        if v is not None:
            vals.append(v)
    if not vals:
        return None
    vals_sorted = sorted(vals)
    n = len(vals_sorted)
    today_v = vals_sorted[-1]  # latest (approximation)
    # Better: get today's value explicitly
    today_str = today.isoformat()
    snap = hist.get(today_str)
    if snap and snap.get(expiry_key) and snap[expiry_key].get(opt_type) is not None:
        today_v = snap[expiry_key][opt_type]
    # Percentile of today's value in history
    below = sum(1 for v in vals_sorted if v < today_v)
    pct = (below / n) * 100 if n > 0 else None
    return {
        "avg": sum(vals) / n,
        "min": min(vals),
        "max": max(vals),
        "percentile": pct,
        "count": n,
    }


def clean_nan(o):
    """Replace any non-finite float with None so output is strict JSON."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: clean_nan(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean_nan(v) for v in o]
    return o


# ─── Main ──────────────────────────────────────────────────
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index_meta, done = [], 0
    # What the page shows now: an underlying that cannot be fetched keeps its last good entry
    idx_path = OUT_DIR / "index.json"
    try:
        old = {u["code"]: u for u in json.loads(idx_path.read_text(encoding="utf-8"))["underlyings"]}
    except (OSError, ValueError, KeyError):
        old = {}
    for under in UNDERLYINGS:
        data = None
        for attempt in range(2):
            try:
                data = scrape_underlying(under)
            except Exception as e:
                print(f"  scrape ERR: {e}")
                data = None
            if data and data["contracts"]:
                break
            time.sleep(2)
        if not data or not data["contracts"] or not data["_meta"]["spot"]["price"]:
            print(f"  {under['code']}: nothing usable, keeping the last data")
            if under["code"] in old:
                index_meta.append(old[under["code"]])
            continue
        done += 1
        today_str = trade_date_of(data["contracts"])
        data["_meta"]["tradeDate"] = today_str

        # Historical IV snapshot
        spot = data["_meta"]["spot"]["price"]
        atm_iv_today = compute_atm_iv_per_expiry(data["contracts"], spot)
        hist = update_history(under["code"], atm_iv_today, today_str)

        # Compute 30D stats and embed in each contract's data
        # (per expiry, put/call)
        iv_stats = {}  # expiry_key -> {put: {...}, call: {...}}
        for exp_key in atm_iv_today.keys():
            iv_stats[exp_key] = {
                "put":  compute_iv_stats(hist, exp_key, "put",  days=30, today_str=today_str),
                "call": compute_iv_stats(hist, exp_key, "call", days=30, today_str=today_str),
            }
        data["_meta"]["ivStats30D"] = iv_stats
        data["_meta"]["ivToday"] = atm_iv_today

        out_path = OUT_DIR / f"{under['code']}.json"
        out_path.write_text(json.dumps(clean_nan(data), ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        print(f"  -> {out_path.name} ({out_path.stat().st_size} bytes)  history: {len(hist)} days")
        index_meta.append({
            "code": under["code"],
            "name": under["name"],
            "short": under["short"],
            "secid": under["secid"],
            "spot": data["_meta"]["spot"],
            "counts": data["_meta"]["counts"],
            "ivStats30D": iv_stats,
            "tradeDate": today_str,
            "updated": data["_meta"]["updated"],
            "ivSeries": constant_maturity_series(hist),
        })

    if not done:
        sys.exit("no underlying could be fetched; files left as they were")

    # Write index manifest
    idx_path.write_text(
        json.dumps(clean_nan({
            "updated": datetime.now(BJ).isoformat(timespec="seconds"),
            "underlyings": index_meta,
        }), ensure_ascii=False, indent=1, allow_nan=False),
        encoding="utf-8",
    )
    print(f"\n✓ index.json: {len(index_meta)} underlyings, {done} fresh")


if __name__ == "__main__":
    main()
