# Contributing
Thank you. The most useful help right now: try the program on another computer and [report](../../issues/new/choose) what happened, with the text of `hoshiframe --doctor`.

## Code
1. Windows x64 and Python 3.14. Run `scripts\setup-dev.ps1`, then `scripts\run-dev.ps1`.
2. Read [Architecture](docs/ARCHITECTURE.md) and the rules in [AGENTS.md](AGENTS.md). They are for people too.
3. For anything large, open an issue first. Keep one change per pull request.
4. Add a test and run the tests of the part you changed, plus `scripts\test.ps1`.
5. In the pull request, say what you tested and what you did not.

Old projects must open and look the same. If that is impossible, explain it in CHANGELOG.md.

Do not add private media, recordings, model files, keys or paths of your computer. `python -m tools.privacy` looks for them.

## License of contributions
You keep your copyright and offer your work under GPL-3.0-only, changes to `agent.py` also under Apache-2.0. Add only code, fonts, pictures and sounds that you may pass on, and name their origin and license. Work made with AI tools is welcome when you understand it, tested it and say so.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
