"""Thin entry point: the PLE engineering harness.

The WebSocket server lives in serve.py; this module re-exports `main` so the
evaluator can run either `python serve.py` or `python harness.py`.
"""

from serve import main

if __name__ == "__main__":
    main()
