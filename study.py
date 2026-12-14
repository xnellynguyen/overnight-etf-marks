"""Can a fresh SPY mark improve a stale VOO or IVV mark? FirstRate minute bars."""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from io import TextIOWrapper
from math import isfinite
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile

M = timedelta(minutes=1)
NIGHTS = [date(2026,12,i) for i in range(6,11)]


@dataclass(frozen=True)
class Bar:
    opening: float
    close: float


@dataclass(frozen=True)
class Mark:
    last: datetime
    decision: datetime
    carry: float
    linked: float
    spy_anchor: datetime
    spy_now: datetime


def bars(path, symbol):
    data={}
    with ZipFile(path) as z, TextIOWrapper(z.open(symbol+"_1min_sample.csv")) as f:
        for row in csv.DictReader(f):
            t=datetime.fromisoformat(row["timestamp"])
            if t.tzinfo is not None or t.second or t.microsecond:
                raise ValueError("Expected minute-start timestamps in New York time")
            if t.date() < NIGHTS[0] or t.date() > NIGHTS[-1] + timedelta(days=1):
                continue
            op,close,volume=(float(row[k]) for k in ("open","close","volume"))
            if not all(map(isfinite,(op,close,volume))) or min(op,close)<=0 or volume<0:
                raise ValueError("Invalid bar")
            key=t+M
            if key in data:
                raise ValueError("Duplicate minute")
            if volume:
                data[key]=Bar(op,close)
    if not data:
        raise ValueError("No data in launch-week window; verify the sample vintage")
    return data


def asof(index, t, max_age):
    i=bisect_right(index,t)-1
    return index[i] if i>=0 and t-index[i]<=max_age*M else None


def estimate(last, at, held, peer, peer_index, peer_age=1):
    # Both SPY marks must already exist at their respective times. Anchoring to
    # holdings' last print avoids accidentally adding price movement twice.
    ref=asof(peer_index,last,peer_age)
    new=asof(peer_index,at,peer_age)
    if ref is None or new is None or new<=ref:
        return None
    carry=held[last].close
    return Mark(last,at,carry,carry*peer[new].close/peer[ref].close,ref,new)


def events(held,peer,start,end,age=3,max_follow=10,peer_age=1,benchmark="open"):
    targets=sorted(t for t in held if start<t<=end)
    ref=sorted(t for t in peer if start<t<=end)
    counts=Counter()
    entries=[]
    for i,last in enumerate(targets):
        at=last+age*M
        if at>=end:
            continue
        next_t=targets[i+1] if i+1<len(targets) else None
        # Online equivalent: do not trigger the timer if a new held-fund bar
        # is already available at the decision time. One timer per gap.
        if next_t is not None and next_t <= at:
            continue
        counts["timers"]+=1
        mark=estimate(last,at,held,peer,ref,peer_age)
        if mark is None:
            counts["missing_peer"]+=1
            continue
        if next_t is None or next_t-at>max_follow*M:
            counts["no_nearby_target"]+=1
            continue
        # next_t is the close timestamp. The bar begins at next_t - 1m, at
        # or after the decision. Its open is the first trade reported in it.
        got=held[next_t].opening if benchmark=="open" else held[next_t].close
        err=lambda price:abs(price/got-1)*10000
        entries.append(dict(night=start.date().isoformat(),time=at.isoformat(timespec="minutes"),
                            age=age, follow=int((next_t-at)/M), carry_bp=err(mark.carry),
                            proxy_bp=err(mark.linked), delta_bp=err(mark.carry)-err(mark.linked)))
    assert counts["timers"]==len(entries)+counts["missing_peer"]+counts["no_nearby_target"]
    return entries,counts


def windows(night):
    return datetime.combine(night,time(21)), datetime.combine(night+timedelta(days=1),time(4))


def run_one(held,spy,**settings):
    per={}
    skips=Counter()
    for d in NIGHTS:
        per[d.isoformat()],cs=events(held,spy,*windows(d),**settings)
        skips+=cs
    return per,skips


def summary(rows):
    if not rows:return (0,None,None,None,None)
    return (len(rows),mean(r["carry_bp"] for r in rows),mean(r["proxy_bp"] for r in rows),
            median(r["delta_bp"] for r in rows),
            100*mean(r["delta_bp"]>1e-8 for r in rows))


def make_report(data, paths):
    out=["# Same index, different overnight tape", "",
         "**Decision tested:** When VOO or IVV has not printed for three minutes, "
         "does a recent SPY price improve our mark for it?", "",
         "Hold each fund's last price as the baseline. The alternative moves that "
         "price by SPY's return from the last held-fund bar to the decision time. "
         "SPY must print within one minute of both times. Use the first trade price "
         "in the next held-fund minute, within ten minutes, as the benchmark. "
         "No cross-session marks, quoted liquidity or simulated fills.", "",
         "| Fund | Stale timers | Scored | Missing SPY inputs | No held-fund trade within horizon | Carry MAE | SPY-linked MAE | Proxy wins |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    def flat(per):return [r for v in per.values() for r in v]
    all_rows=[]
    base={}
    for sym in ("VOO","IVV"):
        per,c=run_one(data[sym],data["SPY"])
        rows=flat(per)
        n,b,a,med,win=summary(rows)
        base[sym]=per
        all_rows.extend(dict(symbol=sym,**r) for r in rows)
        out.append(f"| {sym} | {c['timers']} | {n} | {c['missing_peer']} | "
                   f"{c['no_nearby_target']} | {b:.2f} bp | {a:.2f} bp | {win:.0f}% |")
    out += ["", "## Check results night by night", "",
            "Positive improvement means the SPY-linked mark was closer on average. "
            "Events within a night and across funds are correlated, so these are five night blocks, "
            "not hundreds of independent observations.", "",
            "| Evening (ET) | VOO: events; MAE improvement | IVV: events; MAE improvement |",
            "|---|---:|---:|"]
    for day in NIGHTS:
        d=day.isoformat()
        parts=[]
        for sym in ("VOO","IVV"):
            n,b,a,_,_=summary(base[sym][d])
            parts.append(f"{n}; {b-a:+.2f} bp" if n else "No scored events")
        out.append(f"| {d} | {' | '.join(parts)} |")
    out += ["", "## Sensitivity", "",
            "Settings are separate checks, not a sweep to choose the best threshold.", "",
            "| Setting | Fund | Scored | Carry MAE | Proxy MAE | Median paired improvement |",
            "|---|---|---:|---:|---:|---:|"]
    for label,kwargs in (("2-minute stale timer",dict(age=2)),("5-minute stale timer",dict(age=5)),
                         ("5-minute follow-up cap",dict(max_follow=5)),
                         ("Next bar close instead of first trade",dict(benchmark="close")),
                         ("Require exact SPY minutes",dict(peer_age=0))):
        for sym in ("VOO","IVV"):
            n,b,a,m,_=summary(flat(run_one(data[sym],data["SPY"],**kwargs)[0]))
            out.append(f"| {label} | {sym} | {n} | {b:.2f} bp | {a:.2f} bp | {m:+.2f} bp |"
                       if n else f"| {label} | {sym} | 0 | — | — | — |")
    out += ["", "## Inspect a large miss, not just a win", "",
            "These are illustrative extremes selected after scoring, not further validation.", "",
            "| Fund; time ET | Follow-up bar lag (min) | Carry error | Proxy error |",
            "|---|---:|---:|---:|"]
    for pick in (min,max):
        r=pick(all_rows,key=lambda r:r["delta_bp"])
        out.append(f"| {r['symbol']}; {r['time']} | {r['follow']} | {r['carry_bp']:.2f} bp | {r['proxy_bp']:.2f} bp |")
    out += ["","The study covers only the first five launch-week nights. The data are "
            "positive-volume trade bars as reported by one vendor, not a complete venue tape, "
            "quotes, executable bids or offer sizes. A later first trade is not 3 a.m. fair value; "
            "bid-ask bounce and intervening moves can affect the score. Long gaps with no timely "
            "follow-up are counted but not scored, so the result does not generalize to the quietest gaps.",
            "", "Source ZIP SHA-256 (raw inputs not included):"]
    out.extend(f"- {s}: `{sha256(p.read_bytes()).hexdigest()}`" for s,p in paths.items())
    return "\n".join(out)+"\n",all_rows


def main():
    p=ArgumentParser(description=__doc__)
    for s in ("spy","ivv","voo"):
        p.add_argument("--"+s,type=Path,required=True)
    p.add_argument("--out",type=Path,default=Path("results"))
    args=p.parse_args()
    paths={s.upper():getattr(args,s) for s in ("spy","voo","ivv")}
    report,rows=make_report({s:bars(f,s) for s,f in paths.items()},paths)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"report.md").write_text(report,encoding="utf-8")
    with (args.out/"errors.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(report,end="")


if __name__=="__main__":
    main()
