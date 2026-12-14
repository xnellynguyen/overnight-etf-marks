# Same index, different overnight tape

**Decision tested:** When VOO or IVV has not printed for three minutes, does a recent SPY price improve our mark for it?

Hold each fund's last price as the baseline. The alternative moves that price by SPY's return from the last held-fund bar to the decision time. SPY must print within one minute of both times. Use the first trade price in the next held-fund minute, within ten minutes, as the benchmark. No cross-session marks, quoted liquidity or simulated fills.

| Fund | Stale timers | Scored | Missing SPY inputs | No held-fund trade within horizon | Carry MAE | SPY-linked MAE | Proxy wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| VOO | 187 | 117 | 66 | 4 | 3.24 bp | 2.68 bp | 56% |
| IVV | 82 | 33 | 31 | 18 | 4.63 bp | 3.86 bp | 48% |

## Check results night by night

Positive improvement means the SPY-linked mark was closer on average. Events within a night and across funds are correlated, so these are five night blocks, not hundreds of independent observations.

| Evening (ET) | VOO: events; MAE improvement | IVV: events; MAE improvement |
|---|---:|---:|
| 2026-12-06 | 22; -0.23 bp | 4; -0.59 bp |
| 2026-12-07 | 31; +0.22 bp | 5; -0.49 bp |
| 2026-12-08 | 27; +0.67 bp | 6; +1.18 bp |
| 2026-12-09 | 20; +2.14 bp | 6; +1.67 bp |
| 2026-12-10 | 17; +0.15 bp | 12; +1.10 bp |

## Sensitivity

Settings are separate checks, not a sweep to choose the best threshold.

| Setting | Fund | Scored | Carry MAE | Proxy MAE | Median paired improvement |
|---|---|---:|---:|---:|---:|
| 2-minute stale timer | VOO | 183 | 3.24 bp | 2.66 bp | +0.55 bp |
| 2-minute stale timer | IVV | 53 | 4.12 bp | 3.34 bp | +0.42 bp |
| 5-minute stale timer | VOO | 48 | 3.60 bp | 2.41 bp | +0.83 bp |
| 5-minute stale timer | IVV | 21 | 6.66 bp | 4.66 bp | +1.39 bp |
| 5-minute follow-up cap | VOO | 104 | 3.19 bp | 2.52 bp | +0.56 bp |
| 5-minute follow-up cap | IVV | 26 | 3.81 bp | 3.32 bp | -0.21 bp |
| Next bar close instead of first trade | VOO | 117 | 3.24 bp | 2.70 bp | +0.56 bp |
| Next bar close instead of first trade | IVV | 33 | 4.72 bp | 3.72 bp | +0.54 bp |
| Require exact SPY minutes | VOO | 75 | 3.56 bp | 2.68 bp | +0.55 bp |
| Require exact SPY minutes | IVV | 19 | 5.73 bp | 4.47 bp | +0.54 bp |

## Inspect a large miss, not just a win

These are illustrative extremes selected after scoring, not further validation.

| Fund; time ET | Follow-up bar lag (min) | Carry error | Proxy error |
|---|---:|---:|---:|
| VOO; 2026-12-06T23:59 | 5 | 1.50 bp | 8.76 bp |
| IVV; 2026-12-10T22:31 | 7 | 22.80 bp | 10.85 bp |

The study covers only the first five launch-week nights. The data are positive-volume trade bars as reported by one vendor, not a complete venue tape, quotes, executable bids or offer sizes. A later first trade is not 3 a.m. fair value; bid-ask bounce and intervening moves can affect the score. Long gaps with no timely follow-up are counted but not scored, so the result does not generalize to the quietest gaps.

Source ZIP SHA-256 (raw inputs not included):
- SPY: `1d0b42fe63961e9320b9ea5daf7bd0cc9e253573e38d07e8886f23d5c3f0c2da`
- VOO: `2e0526bf52f418a8d7693b9e2905fa8015b3908777e1ce6b013a62b73eaaeab2`
- IVV: `36fa2f50381fd5a68e109b1d2bb093e91934859796bb667c5d1dd06a2c0965bc`
