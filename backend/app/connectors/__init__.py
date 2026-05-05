"""Platform connectors. Each connector exposes the same shape so the
dashboard can mix sources transparently.
"""

from .base import BaseConnector
from .meta import MetaConnector
from .youtube import YouTubeConnector

__all__ = ["BaseConnector", "MetaConnector", "YouTubeConnector"]
