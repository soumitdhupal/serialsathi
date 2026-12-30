# Contributing to SerialSathi

Thanks for your interest! SerialSathi is early-stage, so small, focused
contributions are the most helpful.

## Getting started

```bash
git clone https://github.com/soumitdhupal/serialsathi
cd serialsathi
pip install -e ".[dev]"
python -m unittest discover -s tests -v
```

## Ways to help

- **Hardware reports**: run `serialsathi monitor` with a real board and open an
  issue with the board, baud rate, line format and what happened. This is the
  single most valuable contribution right now.
- **Bug reports**: include the exact input lines/bytes and the command you ran.
- **Features**: open an issue first for anything large (new outputs, protocols).
- **Docs/examples**: new board sketches (STM32, Pico, ...) are welcome in
  `examples/`; please mark whether you tested on physical hardware.

## Pull requests

- Keep changes focused; one topic per PR.
- Add or update tests for behaviour changes. The full suite must pass.
- Stdlib-first: new runtime dependencies need a strong reason. pyserial stays
  an optional extra.
- Never commit real credentials, tokens or private device data. Simulated or
  sample data must be labelled as such.

## Code style

- Python 3.10+, type hints where sensible, docstrings on public APIs.
- Match the existing module layout: parser / protocol / anomaly / storage /
  simulator / dashboard / report / cli.
