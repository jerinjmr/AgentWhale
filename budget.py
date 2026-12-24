"""Compatibility entry point for existing checkouts."""
from contextlib import ExitStack
from core.scripts.budget import main

if __name__ == "__main__":
    with ExitStack() as stack:
        main(stack)
