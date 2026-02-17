"""
Simple API startup script with error handling.

This script validates the environment and starts the FastAPI server.
"""

import os
import site
import sys
import logging
from pathlib import Path

# Ensure user site-packages (e.g. AppData/Roaming/Python/...) is on PYTHONPATH
# so that uvicorn reload worker processes can find pip --user-installed packages.
_user_site = site.getusersitepackages()
if _user_site:
    current = os.environ.get("PYTHONPATH", "")
    if _user_site not in current:
        os.environ["PYTHONPATH"] = f"{_user_site}{os.pathsep}{current}".strip(os.pathsep)
    if _user_site not in sys.path:
        sys.path.insert(0, _user_site)

# Setup basic logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def check_environment():
    """Validate environment before starting."""
    logger.info("Validating environment...")

    # Check .env file
    env_file = Path(".env")
    if not env_file.exists():
        logger.error(".env file not found. Please create it from .env.example")
        return False

    # Try importing settings
    try:
        from src.config import settings
        logger.info(f"✓ Settings loaded successfully")
        logger.info(f"  - Google API Key: {'✓ Set' if settings.google_api_key else '✗ Missing'}")
        logger.info(f"  - Langfuse Host: {settings.langfuse_host}")
        logger.info(f"  - Environment: {settings.environment}")
        logger.info(f"  - CORS Origins: {settings.cors_origins_list}")
    except Exception as e:
        logger.error(f"✗ Failed to load settings: {e}")
        return False

    # Check critical dependencies
    try:
        import fastapi
        import langchain_google_genai
        import langgraph
        logger.info("✓ Critical dependencies installed")
    except ImportError as e:
        logger.error(f"✗ Missing dependency: {e}")
        logger.error("Run: poetry install")
        return False

    # Check if agents can be imported
    try:
        from src.agents.graph import InvestigationGraph
        logger.info("✓ Agent graph imports successfully")
    except Exception as e:
        logger.error(f"✗ Failed to import agents: {e}")
        logger.error("This might be okay if you haven't implemented all agents yet")

    return True


def start_server():
    """Start the FastAPI server."""
    logger.info("\n" + "="*60)
    logger.info("Starting Financial Investigation Platform API")
    logger.info("="*60 + "\n")

    # Import uvicorn here to avoid import errors during validation
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )


if __name__ == "__main__":
    try:
        if check_environment():
            logger.info("\n✓ All checks passed. Starting server...\n")
            start_server()
        else:
            logger.error("\n✗ Environment validation failed. Please fix the issues above.")
            sys.exit(1)
    except KeyboardInterrupt:
        logger.info("\nShutting down...")
    except Exception as e:
        logger.error(f"\nFatal error: {e}", exc_info=True)
        sys.exit(1)
