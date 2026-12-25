import logging

from .client import GooglePlayClient
from .constants import Age, Availability, Category, Collection, Sort
from .exceptions import (
    AppNotFound, GooglePlayError, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
    RpcError,
)
from .models import AppDetails, AppOverview, DescriptionTranslation, Review, Sale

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
    "Availability",
    "GooglePlayError",
    "AppNotFound",
    "HttpStatusError",
    "NetworkError",
    "ParsingError",
    "QuotaExceeded",
    "RpcError",
    "AppDetails",
    "AppOverview",
    "DescriptionTranslation",
    "Review",
    "Sale",
    "__version__",
]
