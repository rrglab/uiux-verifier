# Agent instructions — uiux-verifier

Check a trusted local website prototype in a real browser at three screen sizes. Requires Git, Python 3.11+, pip, internet access to install Playwright and Chromium, and their OS dependencies. No model key.

## Install and verify

```sh
git clone https://github.com/rrglab/uiux-verifier.git
cd uiux-verifier
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m playwright install chromium
python -m uiux_verify demo ./demo-results
python -m unittest discover -s tests -v
```

On Linux/macOS, the demo writes screenshots and receipt.json under demo-results/evidence. If Chromium reports missing system libraries, use Playwright's OS dependency instructions. For your own trusted prototype, see examples/brief.json and the verify command below. Use a fresh evidence directory outside the candidate. This is not a sandbox.

## Execution rules

- Read README.md and the supplied example before changing inputs.
- Report the actual command, exit status, observed output and any skips or errors. Do not claim a result you have not observed.
- Use an isolated working directory; never expose credentials or private inputs. Ask before enabling external effects or paid services.
