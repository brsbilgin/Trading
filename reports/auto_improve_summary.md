# Auto Improve Summary

- cycle: 1
- symbol: BTCUSDT
- lookback_days: 365
- attempts: 4
- filters: min_trades=14, max_dd=23.0, min_test_return=-0.75, min_val_pf=0.8999999999999999
- passed_filters_count: 0/40
- fallback_used: True
- fallback_reason: all candidates failed hard filters; exporting best-ranked fallback from final attempt

## Best Candidate

EMA(8,50) | trend=150 | score=-1000000000.0000 | train=-0.3316% | val=-1.7737% | test=0.0986% | val_dd=2.0700% | val_pf=0.2624 | val_trades=28

## Change vs Previous Cycle

Prev best EMA(8,50) | delta val=-1.7737% | delta test=+0.1760%

## Top 10 Candidates

| rank | ema | trend | score | train% | val% | test% | val_dd% | val_pf | trades | passed |
|---:|:---:|:---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| 1 | 8/50 | 150 | -1000000000.0000 | -0.3316 | -1.7737 | 0.0986 | 2.0700 | 0.2624 | 28 | False |
| 2 | 8/34 | 150 | -1000000000.0000 | -1.7461 | -1.6827 | 0.1979 | 1.7064 | 0.2004 | 22 | False |
| 3 | 8/80 | 150 | -1000000000.0000 | -0.1651 | -1.7096 | -0.2381 | 2.0659 | 0.1729 | 24 | False |
| 4 | 12/80 | 150 | -1000000000.0000 | -0.3303 | -1.9503 | 0.1006 | 2.2238 | 0.1197 | 26 | False |
| 5 | 20/80 | 150 | -1000000000.0000 | 0.7849 | -1.2164 | -0.6617 | 1.5443 | 0.1908 | 18 | False |
| 6 | 30/80 | 150 | -1000000000.0000 | 1.0674 | -1.3851 | -0.9583 | 1.8101 | 0.1371 | 18 | False |
| 7 | 12/34 | 150 | -1000000000.0000 | -0.3808 | -1.6104 | 0.6138 | 1.8640 | 0.3221 | 24 | False |
| 8 | 30/34 | 150 | -1000000000.0000 | 0.2710 | -1.8026 | 0.5978 | 2.1054 | 0.1698 | 22 | False |
| 9 | 12/50 | 150 | -1000000000.0000 | -0.1076 | -2.1136 | 0.3172 | 2.3542 | 0.1614 | 24 | False |
| 10 | 30/50 | 150 | -1000000000.0000 | -0.5877 | -0.9862 | 0.0069 | 1.4531 | 0.1933 | 18 | False |
