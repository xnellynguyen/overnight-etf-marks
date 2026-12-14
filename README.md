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
