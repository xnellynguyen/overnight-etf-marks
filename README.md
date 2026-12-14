# Same Index, Different Overnight Tape

**When the ETF you hold hasn't traded lately, does a fresher sibling ETF make a better temporary mark?** This study uses real SPY, VOO and IVV trade bars during the first five nights of December 2026 exchange overnight trading. The funds track the same index, but their trades arrive at different times.

Start with **[the desk note](report.md)**. In the primary three-minute setup, updating a stale mark with SPY's return reduced average absolute error from **3.24 to 2.68 bp on 117 VOO episodes** and **4.63 to 3.86 bp on 33 IVV episodes**. The improvement was small and did not appear every night. The IVV proxy beat a simple carry on only **48%** of scored episodes, so lower average error does not mean it was usually the better mark. It is a corroborating mark, not a standing instruction to overwrite prices.

## Run

Python 3.10+ standard library. Get the matching FirstRate Data ZIPs for [SPY](https://firstratedata.com/i/etf/SPY), [VOO](https://firstratedata.com/i/etf/VOO), and [IVV](https://firstratedata.com/i/etf/IVV). They rotate; match the fingerprints in the desk note. No raw tapes included.

```bash
python -m unittest -v
python study.py --spy path/to/SPY.zip --voo path/to/VOO.zip --ivv path/to/IVV.zip
```

The episode fires once when three minutes have elapsed without a new bar. SPY has to be fresh at both the last held-fund bar and the decision time. The estimator sees only completed bars. The next target bar's first reported trade enters evaluation afterward. Missing SPY inputs and gaps with no nearby follow-up stay visible in the table. The sample is too short to estimate whether the improvement persists across regimes, and trade prints cannot answer questions about quote depth or achievable fills.

## Resolve a mark at a specific time

The research replay uses [`MarkResolver`](mark_resolver.py). It checks the held ETF first,
then a configured same-index sibling, and returns an unavailable mark if neither
passes. Its output includes the input timestamp, age, reason code and both
anchor timestamps for a sibling mark. It never turns that price into a fill
estimate or a trade instruction.

```python
from datetime import datetime
from mark_resolver import MarkResolver, PriceHistory

# Small fictional example. Timestamps are completed-bar availability times.
session_open = datetime(2026, 12, 6, 21, 0)
last_voo_bar = datetime(2026, 12, 6, 21, 1)
decision = datetime(2026, 12, 6, 21, 4)
resolver = MarkResolver(
    {"VOO": PriceHistory({last_voo_bar: 100.00}),
     "SPY": PriceHistory({last_voo_bar: 200.00, decision: 202.00})},
    {"VOO": "SPY"},
)
mark = resolver.resolve("VOO", decision, session_open)
print(mark.method.value, mark.price, mark.reason, mark.execution_status)
# sibling 101.0 STALE_ETF_LINKED_TO_SIBLING not_evaluated
```

The launch-week replay uses New York wall-clock timestamps (no DST transition in
the window). For other inputs, use timezone-aware prices and matching session
boundaries. The caller supplies the session open and is responsible for querying
within that session. The sibling map is explicit; there is no automatic
substitution across unrelated funds.
