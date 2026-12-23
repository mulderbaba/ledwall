"""Entry point: python -m ledwall"""

import logging

from . import __version__


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("ledwall %s: skeleton only, nothing to run yet", __version__)


if __name__ == "__main__":
    main()
