"""Enable `python -m headless_import ...` execution."""

from .cli import main


if __name__ == "__main__":
    raise SystemExit(main())
