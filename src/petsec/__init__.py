"""PetSec — tamagotchi de seguridad de red con IA, en tu terminal."""

__version__ = "0.5.0"


def main() -> None:
    """Entry point de la CLI `petsec`."""
    from petsec.cli import run

    raise SystemExit(run())
