import logging

from .client import GooglePlayClient
from .constants import (
    Age, AppCluster, Availability, Category, Collection, DataCategory, DataPurpose, DataType,
    Sort, WearOsSupport,
)
from .exceptions import (
    AppNotFound, GooglePlayError, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
    RpcError,
)
from .models import (
    AppDetails, AppOverview, ChartRank, ChildrenAudience, DataSafety, DeclaredData,
    DescriptionTranslation, Developer, DeveloperLegalInfo, PcVersion, PermissionGroup, Review,
    Sale, SigningCertificate, SystemRequirement, Tag, TeacherNote,
)

# Library version (single-source versioning for packaging)
__version__ = "0.1.9"

# Without a handler of the application, skipped entries stay silent.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "GooglePlayClient",
    "AppCluster",
    "Category",
    "Collection",
    "DataCategory",
    "DataPurpose",
    "DataType",
    "Sort",
    "WearOsSupport",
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
    "ChartRank",
    "ChildrenAudience",
    "DataSafety",
    "DeclaredData",
    "DescriptionTranslation",
    "Developer",
    "DeveloperLegalInfo",
    "PcVersion",
    "PermissionGroup",
    "Review",
    "Sale",
    "SigningCertificate",
    "SystemRequirement",
    "Tag",
    "TeacherNote",
    "__version__",
]
