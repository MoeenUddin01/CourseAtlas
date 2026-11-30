import sys

from course_atlas.config.settings import Settings, get_settings
from course_atlas.core.logging import get_logger, setup_logging


def main() -> int:
    """Main entrypoint for CourseAtlas Phase 1.

    Initializes configuration and logging, confirms application startup,
    and cleanly exits.
    """
    settings: Settings = get_settings()
    setup_logging(settings.log_level)
    logger = get_logger("course_atlas")

    logger.info("Initializing %s v%s...", settings.app_name, settings.app_version)
    logger.info("Environment: %s", settings.environment)
    logger.info("Categories config path: %s", settings.categories_path)

    # Startup confirmation
    print(f"=== {settings.app_name} (v{settings.app_version}) ===")
    print(f"Environment: {settings.environment}")
    print("Startup completed successfully. Phase 1 foundation is operational.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
