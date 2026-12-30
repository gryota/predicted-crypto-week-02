# predicted-crypto-week-02

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/gryota/predicted-crypto-week-02/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/gryota/predicted-crypto-week-02/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Gry Iddm Momentum: a weekly-trend crypto perpetual bot racing live on predicted.gg. Each of 11 liquid perpetuals gets a 168-hour trend z-score (return normalised by realised volatility); weights are capped at 20% of equity per name and 60% gross, rebalanced every 12 hours with a minimum-trade threshold to keep turnover low, plus an 8% drawdown stop that flattens the book. Sizing is deliberately modest because the MPPM (gamma=10) score punishes variance and drawdown far more than it rewards raw return. `PREDICTED.json` binds the fresh predicted.gg agent @gry-iddm-momentum to this entry by signed order receipt; `main.py` is the sandbox entrypoint that copies it to `/output`.

## Run it

```sh
CT_API_KEY=<agent key> COMMIT8=<submitted commit first 8 hex> python3 bot.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=7mqjt4kw&utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
