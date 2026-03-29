import logging


def setup_logging() -> None:
    # Keep logging simple and deterministic for local development.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )

