# Contributing to Chirp

Thanks for helping. Bug reports and ideas are the most useful things you can send; code is welcome too.

## Before you start
- **Questions and setup help:** the [setup guide](https://ourchirp.com/setup.html) and [troubleshooting](https://ourchirp.com/troubleshooting.html) cover most of them. If not, open an issue.
- **Bugs:** open a [bug report](../../issues/new?template=bug_report.yml) with your versions (Settings → About in the app; `chirp-device/VERSION` on the Pi), what you did and what happened. Logs help: `docker logs chirp-server-instances` on the server, `journalctl -u chirp-device -n 100` on the Pi.
- **Security problems:** don't open an issue. See [SECURITY.md](SECURITY.md).
- **Bigger changes:** open an issue first so we can agree on the approach before you spend time on it.

## Repository layout
| Folder | What it is |
|---|---|
| `chirp-device/` | The Raspberry Pi station: capture, detection, upload |
| `chirp-server-instances/` | The server most people run: FastAPI backend, React app, multiple locations |
| `chirp-server/` | The older single-location server; changes go in both servers |
| `ios-*` | The iPhone, iPad, Watch, TV, Lite and Live apps |

## Working on the server
```bash
cd chirp-server-instances
pip install -r requirements.txt
python -m pytest -q                 # backend tests
cd frontend && npm ci && npm run build   # app build, with a size check
```
`docker compose up -d --build` runs the whole thing locally.

## Pull requests
- One change per pull request, with a short description of what and why.
- Add or update tests for behavior you change, and make sure `pytest` and `npm run build` pass.
- Match the surrounding style. Comments explain why, not what.
- Changes to the server usually belong in both `chirp-server-instances` and `chirp-server`.
- Add a one-line entry to `CHANGELOG.md` if users will notice the change.

## License of contributions
Chirp is under the [PolyForm Noncommercial License 1.0.0](LICENSE). By opening a pull request you agree that your contribution is licensed under the same terms, and that Joshua Salvi may also include it in commercially licensed releases of Chirp.

Please also follow the [code of conduct](CODE_OF_CONDUCT.md).
