import sys
from loguru import logger

from src.core.bot import Bot


def main():
    print("=" * 50)
    print("  Diablo II: Resurrected - Farming Bot")
    print("=" * 50)
    print()
    print("  Press F12 to stop the bot at any time")
    print()

    try:
        bot = Bot()
        bot.start()
    except KeyboardInterrupt:
        logger.info("Shutdown requested")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
