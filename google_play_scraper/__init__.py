import logging

from .client import GooglePlayClient
from .constants import (
    Age, AnswerChoice, AppCluster, AppEventKind, Availability, Category, Collection,
    DataCategory, DataPurpose, DataType, DeviceType, IntegrationKind, Promotion,
    ReviewSentiment, SitemapKind, Sort, WearOsSupport,
)
from .exceptions import (
    AppNotFound, GooglePlayError, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
    ReviewNotFound, RpcError,
)
from .models import (
    AppDetails, AppEvent, AppOverview, CategoryInfo, ChartRank, ChildrenAudience, DataSafety,
    DeclaredData, DescriptionTranslation, Developer, DeveloperLegalInfo, DeviceDetails,
    DeviceIntegration, EditorialStory, HomeRow, PcVersion, PermissionGroup, Review,
    ReviewAnswer, ReviewVersion, Sale, SigningCertificate, SitemapEntry, SystemRequirement, Tag,
    TeacherNote,
)

# Library version (single-source versioning for packaging)
__version__ = "0.3.0"

# Without a handler of the application, skipped entries stay silent.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "GooglePlayClient",
    "AnswerChoice",
    "AppCluster",
    "AppEventKind",
    "Category",
    "Collection",
    "DataCategory",
    "DataPurpose",
    "DataType",
    "DeviceType",
    "IntegrationKind",
    "Promotion",
    "ReviewSentiment",
    "SitemapKind",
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
    "ReviewNotFound",
    "RpcError",
    "AppDetails",
    "AppEvent",
    "AppOverview",
    "CategoryInfo",
    "ChartRank",
    "ChildrenAudience",
    "DataSafety",
    "DeclaredData",
    "DescriptionTranslation",
    "Developer",
    "DeveloperLegalInfo",
    "DeviceDetails",
    "DeviceIntegration",
    "EditorialStory",
    "HomeRow",
    "PcVersion",
    "PermissionGroup",
    "Review",
    "ReviewAnswer",
    "ReviewVersion",
    "Sale",
    "SigningCertificate",
    "SitemapEntry",
    "SystemRequirement",
    "Tag",
    "TeacherNote",
    "__version__",
]
