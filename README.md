# vpngate-jp-pool

Auto-refreshed Japan residential exit pool from VPN Gate public volunteer
nodes, for use as Mihomo `proxy-providers`.

- `pool/jp-clean.yaml` — preferred JP nodes (TCP only)
- `pool/jp-backup.yaml` — backup JP nodes (public-vpn segment)
- GitHub Actions regenerates both files every 6 hours
  (`.github/workflows/refresh.yml` + `scripts/refresh_pool.py`).
  If generation fails, the previous files are kept.

Node generation uses `scripts/build_clash.py` from
[erick-hj010/vpngate-auto-sub](https://github.com/erick-hj010/vpngate-auto-sub)
(MIT, see `LICENSE.upstream`).

These are volunteer household nodes: quality varies, IPs rotate.
Do not route important accounts, passwords, or payments through them.
