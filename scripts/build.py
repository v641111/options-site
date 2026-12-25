# -*- coding: utf-8 -*-
"""index.html of options.zxcapitalgroup.com, in the look of the main site.

    python scripts/build.py        needs the main site's folder beside this one (../zxcapital-site)

Head, menu, footer and the shared files come from the main site, so run this again after its menu or design changes, and
usoption-site/scripts/build.py too: it uses write(), opt.css and opt.js from here with its own words and data (us.js).
No figures are built in: the browser reads data/*.json, which scripts/run_loop.py refreshes every ten minutes.
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(os.path.dirname(HERE), "zxcapital-site")
sys.path.insert(0, os.path.join(MAIN, "scripts"))
os.chdir(MAIN)
import zx_ui as ui  # noqa: E402

SITE = "https://zxcapitalgroup.com"
SHARED = ["zx/zx.css", "zx/zx.js", "zx/share.js", "zx/shr.css", "zx/wheel.svg", "logo.svg", "wechat-qr.png"]


def seg(i, key, opts):
    return f'<div class="sg" id="{i}" data-k="{key}">' + "".join(f'<button type="button" data-v="{v}">{t}</button>' for v, t in opts) + "</div>"


def sel(key, label, opts, tip="", when=""):
    return (f'<label class="pk"{f" data-tip={chr(34)}{ui.esc(tip)}{chr(34)}" if tip else ""}{f" data-if={chr(34)}{when}{chr(34)}" if when else ""}>{label}<select data-k="{key}">'
            + "".join(f'<option value="{v}">{t}</option>' for v, t in opts) + "</select></label>")


def rng(key, label, lo, hi, step, tip="", when=""):
    return (f'<label class="pk"{f" data-tip={chr(34)}{ui.esc(tip)}{chr(34)}" if tip else ""}{f" data-if={chr(34)}{when}{chr(34)}" if when else ""}>{label}'
            f'<input type="range" data-k="{key}" min="{lo}" max="{hi}" step="{step}"><output></output></label>')


def body(c):
    find = ('<div class="ub"><input id="q" type="search" placeholder="代码或名称" aria-label="搜代码或名称" autocomplete="off"><div class="sg" id="grp"></div>'
            '<button class="gh" id="exg" type="button">展开</button></div>') if c["groups"] else ""
    return (f'<main class="op"><header class="ph"><div><h1>{c["h1"]}</h1><p class="sub" id="lead">{c["lead"]}</p><p class="stt n" id="stt" aria-live="polite"></p></div><div class="tp" id="tops"></div></header>'
            f'<section class="us">{find}<div class="ust" id="strip"></div></section><section class="wk" id="wk"><div class="lc">'
            + seg("tab", "view", (("chain", "期权链"), ("pick", "卖方精选"), ("iv", "IV 对比"))) + seg("ty", "type", c["types"]) + f'<div class="lc" data-for="chain pick">{c["money"]}</div>'
            + f'<span class="r"><button type="button" id="rf" aria-label="刷新数据"><svg viewBox="0 0 16 16"><path d="M13.6 6.2A6 6 0 1 0 14 8.6M13.9 2.6v3.8h-3.8"/></svg></button><span id="shb"></span></span></div>'
            f'<div class="lc l2{" wx" if c["groups"] else ""}" data-for="chain"><select class="sel" id="under" aria-label="选标的"></select><span class="n" id="spot"></span><span id="fav"></span><div class="sg" id="exps"></div>'
            + sel("mny", "虚实", (("otm", "虚值和平值"), ("itm", "实值"), ("all", "全部")), "虚值是股价还没到行权价，卖方通常卖虚值。") + sel("coi", "持仓", c["coi"], "未平仓太少的合约挂单稀，很难按表里的价格成交。") + "</div>"
            f'<div class="lc l2" data-for="pick">{c["pick"]}</div><div class="lc l2" data-for="iv">{c["iv"]}</div><p class="er1" id="err" hidden></p>'
            '<div class="gd" id="gd"><div><p class="why" id="why"></p><figure id="ct" hidden></figure><div class="tw"><table><thead id="th"></thead><tbody id="tb"><tr class="em"><td>正在读取合约……</td></tr></tbody></table></div>'
            '<button class="more" id="more" type="button" hidden></button></div><aside id="pn" aria-label="这张合约"></aside></div></section>'
            '<section class="light"><h2>三件事看懂这张表</h2><div class="st3">' + "".join(f"<div><b>{a}</b><p>{b}</p></div>" for a, b in c["learn"]) + "</div></section>"
            f'<section class="rk"><h2>风险</h2><p>{c["risk"]}</p><p>{c["source"]}</p><p class="lk">' + "".join(f'<a class="go" href="{u}">{t}</a>' for t, u in c["links"]) + "</p></section></main>")


def write(c, home, mine):
    """The page for one site: c is its words, home its folder, mine its own script."""
    own = os.path.join(home, "assets", "zx")
    os.makedirs(own, exist_ok=True)
    for f in SHARED:
        shutil.copyfile(os.path.join(MAIN, "assets", f), os.path.join(home, "assets", f))
    for f in ("opt.css", "opt.js"):
        if home != HERE:
            shutil.copyfile(os.path.join(HERE, "assets", "zx", f), os.path.join(own, f))
    asset = ui.asset

    def local(name):
        """The main site's hash function, for the three files that live here."""
        if name not in ("opt.css", "opt.js", mine):
            return asset(name)
        root, ui.ROOT = ui.ROOT, home
        try:
            return asset(name)
        finally:
            ui.ROOT = root
    ui.asset = local
    h = ui.g.head(c["title"], c["desc"], "/zh/opt/", "zh")
    h = re.sub(r'<link rel="alternate" hreflang="[^"]*"[^>]*>\n?', "", h)
    h = h.replace(ui._old_head(), ui._head("zh", "zx.css", "shr.css", "opt.css"))
    h = h.replace('<meta charset="UTF-8">', '<meta charset="UTF-8"><meta name="msvalidate.01" content="249DFA1C95B31F5E05AB70A0BA49879D">', 1).replace(SITE + "/zh/opt/", c["own"] + "/")
    h += ui.nav("zh", "/zh/", c["own"] + "/", SITE + c["tab"]) + body(c) + ui.footer("zh") + '<div class="tip" id="tip"></div>'
    h += "".join(f'<script src="{local(x)}"></script>' for x in ("zx.js", "share.js", "opt.js", mine)) + "</body></html>"
    # everything but the copied files lives on the main site
    keep = "|".join(re.escape("/assets/" + f) for f in SHARED + ["zx/opt.css", "zx/opt.js", "zx/" + mine])
    h = re.sub(rf'(href|src)="(?!(?:{keep})(?:\?|"))(/(?!/)[^"]*)"', rf'\1="{SITE}\2"', h)
    h = h.replace("fetch('/data/wechat.json')", f"fetch('{SITE}/data/wechat.json')")
    with open(os.path.join(home, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(h)
    ui.asset = asset
    print("wrote", os.path.join(home, "index.html"), len(h.encode()) // 1024, "KB; canonical", re.search(r'canonical" href="([^"]+)', h)[1])


CN = dict(
    own="https://options.zxcapitalgroup.com", tab="/a-share/", h1="A股期权", groups=False,
    title="A股 ETF 期权卖方收益率：年化、安全垫和行权概率 | 珍兴资本",
    desc="9 只 A 股 ETF 期权卖出认沽、认购的年化收益率：安全垫、行权概率、IV 历史分位、跨标的精选，盘中每 10 分钟刷新。",
    lead="卖一张期权能收多少、离亏钱多远、多大可能被行权。9 只 ETF 的全部合约，盘中每 10 分钟更新。",
    types=(("P", "卖认沽"), ("C", "卖认购")), coi=(("0", "不限"), ("500", "500 张以上")),
    money=sel("margin", "资金", (("cash", "现金担保 / 备兑"), ("exchange", "交易所保证金")), "现金担保：卖认沽时备足 行权价 × 10000 的现金；备兑：持有 10000 份 ETF 再卖认购。\n交易所保证金：收益率高数倍，但下跌要追加保证金。")
    + rng("uplift", "券商上浮", 0, 50, 5, "券商通常在交易所标准上多收 10% 到 30%。", "margin=exchange") + sel("px", "成交价", (("bid", "买一价"), ("mid", "中间价")), "买一价能立刻成交；挂中间价收得多一点，不一定成交。"),
    pick=rng("fDelta", "行权概率不超过", 5, 50, 5, "用 Delta 近似，卖方常用 15% 到 30%。") + sel("days", "剩余天数", (("0-30", "30 天以内"), ("10-70", "10 到 70 天"), ("0-999", "全部")))
    + sel("oi", "持仓", (("0", "不限"), ("500", "500 张以上"), ("3000", "3000 张以上"))) + sel("per", "每只标的", (("2", "最多 2 张"), ("99", "不限"))),
    iv=sel("ivk", "比较", (("atm", "平值合约"), ("otm5", "虚值 5% 的合约"))),
    learn=(("年化只算时间价值", "年化 = 时间价值 ÷ 占用资金 × 365 ÷ 剩余天数，也就是标的不动、拿到到期能落袋的部分。实值合约里的内在价值，被行权时要还回去，不算收益。"),
           ("安全垫和行权概率", "安全垫是标的还能跌多少（卖认购是涨多少）才开始亏钱。行权概率用 Delta 近似。两样越安全，年化越低。"),
           ("两种占用资金", "现金担保或备兑，备足行权价 × 10000 的现金或 10000 份 ETF，不会爆仓。用交易所保证金，收益率高数倍，但行情不利时要追保，可能被强平。")),
    risk="卖认沽的最大亏损是（行权价 − 权利金）× 10000 元一张。没有持有 ETF 就卖认购，亏损理论上没有上限。交易所保证金每天按市价重算，剧烈行情里可能被强平。",
    source="数据来自新浪财经和东方财富，盘中约每 10 分钟抓取一次，有几分钟延迟。保证金按当前价近似，交易所实际按前结算价计算。只供参考，不构成投资建议。",
    links=(("美股期权", "https://usoption.zxcapitalgroup.com/"), ("LOF 溢价套利", "https://lof.zxcapitalgroup.com/"), ("可转债", "/zh/cb/"), ("A 股", "/zh/a-share/")))

if __name__ == "__main__":
    write(CN, HERE, "cn.js")
