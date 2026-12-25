import logging

from .client import GooglePlayClient
from .constants import Category, Collection, Sort, Age
from .exceptions import (
    AppNotFound, GooglePlayError, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
    RpcError,
)
from .models import AppDetails, AppOverview, Review

# Library version (single-source versioning for packaging)
__version__ = "0.1.9"

# Without a handler of the application, skipped entries stay silent.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "GooglePlayClient",
    "Category",
    "Collection",
    "Sort",
    "Age",
    "GooglePlayError",
    "AppNotFound",
    "HttpStatusError",
    "NetworkError",
    "ParsingError",
    "QuotaExceeded",
    "RpcError",
    "AppDetails",
    "AppOverview",
    "Review",
    "__version__",
]
