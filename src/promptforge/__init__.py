"""PromptForge AI — local-first storyboard + Agent Skill tools."""

__version__ = "2.6.0"

# v2.5/v2.6 layer modules, exposed for library users (the CLI and
# MCP server import the same submodules directly).
from . import cameramoves, lottie, shotspec, techniques, timeline  # noqa: E402,F401

__all__ = ["__version__", "cameramoves", "lottie", "shotspec",
           "techniques", "timeline"]
