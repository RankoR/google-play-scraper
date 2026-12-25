from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, HttpUrl, Field, BeforeValidator
from typing_extensions import Annotated

from .constants import (
    Age, AnswerChoice, AppEventKind, Availability, Category, DataCategory, DataPurpose, DataType,
    DeviceType, IntegrationKind, SitemapKind, WearOsSupport,
)


# -- Helpers for Validators --

def _coerce_int(v: Any) -> int:
    if isinstance(v, int):
        return v
    if isinstance(v, str):
        # Handles "5,000,000+" -> 5000000
        clean = v.replace(",", "").replace("+", "").split(" ")[0]
        if clean.isdigit():
            return int(clean)
    return 0


def _coerce_float(v: Any) -> float:
    if isinstance(v, (float, int)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(",", "."))
        except ValueError:
            pass
    return 0.0


def _coerce_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    return bool(v)


def _coerce_histogram(v: Any) -> Dict[str, int]:
    if isinstance(v, dict):
        return v
    return {str(i): 0 for i in range(1, 6)}


CoercedInt = Annotated[int, BeforeValidator(_coerce_int)]
CoercedFloat = Annotated[float, BeforeValidator(_coerce_float)]
CoercedBool = Annotated[bool, BeforeValidator(_coerce_bool)]
CoercedHistogram = Annotated[Dict[str, int], BeforeValidator(_coerce_histogram)]


class Sale(BaseModel):
    """A running reduction of the price of an app."""
    original_price: float
    original_price_text: Optional[str] = None
    # Google leaves it out for some sales; the two prices tell it then.
    discount_percent: Optional[int] = None
    ends: Optional[datetime] = None


class AppOverview(BaseModel):
    """App details used in lists/search.

    `summary` and `developer_id` are `None` in lists, because Google leaves them out
    there. `developer_id` is the numeric ID that every developer has.
    """
    app_id: str
    title: str
    icon: Optional[HttpUrl] = None
    developer: Optional[str] = None
    developer_id: Optional[str] = None
    score: Optional[CoercedFloat] = None
    score_text: Optional[str] = None
    price: Optional[CoercedFloat] = None
    currency: Optional[str] = None
    price_text: Optional[str] = None
    # Whether the app costs nothing at the moment, also because of a sale.
    free: Optional[bool] = None
    sale: Optional[Sale] = None
    # Localized, for example `$0.99 - $99.99 per item`.
    in_app_price_range: Optional[str] = None
    # Whether Google Play Pass includes the app in the requested country.
    in_play_pass: Optional[bool] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    description_html: Optional[str] = None
    genre: Optional[str] = None
    installs: Optional[str] = None
    content_rating: Optional[str] = None
    header_image: Optional[HttpUrl] = None
    # For all device types together.
    screenshots: List[HttpUrl] = Field(default_factory=list)
    video: Optional[HttpUrl] = None


class DescriptionTranslation(BaseModel):
    """Origin of a description that Google translated by machine.

    Google detects the original language itself and can be wrong: the original may
    already be in the requested language and equal the translation. The language
    names are in the requested language, for example `German (Germany)`.
    """
    source_language: Optional[str] = None
    target_language: Optional[str] = None
    original_description: Optional[str] = None
    original_description_html: Optional[str] = None


class DeclaredData(BaseModel):
    category: DataCategory
    data_type: DataType
    purposes: List[DataPurpose] = Field(default_factory=list)
    # Whether users can choose not to provide the data. `None` for shared data, where
    # developers do not declare it.
    optional: Optional[bool] = None


class DataSafety(BaseModel):
    """The data-safety declaration: a statement by the developer, not by Google.

    The practices are `None` when the declaration does not say.
    """
    shared: List[DeclaredData] = Field(default_factory=list)
    collected: List[DeclaredData] = Field(default_factory=list)
    encrypted_in_transit: Optional[bool] = None
    deletion_on_request: Optional[bool] = None
    deletion_urls: List[HttpUrl] = Field(default_factory=list)
    independent_security_review: bool = False


class PermissionGroup(BaseModel):
    """Permissions that Google Play lists under one heading.

    All texts are localized. Google does not send the names of the Android permissions.
    """
    # `None` for the permissions without a heading.
    name: Optional[str] = None
    # Does not depend on the language, for example `location_on`.
    key: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)


class SigningCertificate(BaseModel):
    """Fingerprints of a certificate that signs the installed app.

    Both are lowercase hexadecimal text without separators, as `apksigner` prints them.
    """
    sha1: str
    sha256: str


class SystemRequirement(BaseModel):
    # Localized component, for example `Graphics card`. Some games list only values.
    name: Optional[str] = None
    # In the words of the developer.
    value: str


class PcVersion(BaseModel):
    """Version of a game for computers."""
    # Whether the developer offers a build for Windows. Without one, the Android version
    # runs in Google Play Games on PC, and there are no requirements.
    native: bool = False
    requirements: List[SystemRequirement] = Field(default_factory=list)


class ChartRank(BaseModel):
    """Position of an app in a chart of the requested country."""
    rank: int
    # Localized name, for example `top free social`.
    chart: str


class Tag(BaseModel):
    """Label that Google Play gives a game, for example `Match 3`."""
    # Does not depend on the language, for example `/m/01z747`.
    id: Optional[str] = None
    name: str
    # Set when the tag stands for a category.
    category: Union[Category, str, None] = None
    # Store page with other apps for the tag: a category or a search.
    url: Optional[HttpUrl] = None


class TeacherNote(BaseModel):
    """One heading of the reasons why teachers approved an app."""
    title: str
    points: List[str] = Field(default_factory=list)


class ChildrenAudience(BaseModel):
    """What the page of an app says about children as an audience."""
    # Localized, for example `Ages up to 12`.
    ages: str
    age_ranges: List[Age] = Field(default_factory=list)
    teacher_approved: bool = False
    teacher_notes: List[TeacherNote] = Field(default_factory=list)


class DeveloperLegalInfo(BaseModel):
    """Legal identity of a developer, which can be a person or a company."""
    # Often differs from the developer name of the app.
    name: str
    email: Optional[str] = None
    # Usually on several lines.
    address: Optional[str] = None
    phone: Optional[str] = None


class AppDetails(AppOverview):
    """Detailed app information."""
    # Set when `description` is a machine translation. Google may translate `summary`
    # in the same way, without a mark.
    description_translation: Optional[DescriptionTranslation] = None
    min_installs: CoercedInt = 0
    max_installs: CoercedInt = 0
    ratings: CoercedInt = 0
    reviews: CoercedInt = 0
    histogram: CoercedHistogram = Field(default_factory=dict)
    # `None` when Google sends no status, or one that this version does not know.
    # `available` is `False` in pre-registration; `availability` tells them apart.
    available: Optional[bool] = None
    availability: Optional[Availability] = None
    offers_iap: CoercedBool = False
    contains_ads: Optional[bool] = None
    android_version: Optional[str] = None
    developer_url: Optional[HttpUrl] = None
    developer_email: Optional[str] = None
    developer_website: Optional[HttpUrl] = None
    # The legal address, unless Google sends another one for contact.
    developer_address: Optional[str] = None
    developer_phone: Optional[str] = None
    developer_legal: Optional[DeveloperLegalInfo] = None
    privacy_policy: Optional[HttpUrl] = None
    genre_id: Optional[str] = None
    # `None` in pre-registration, and for a few other apps. The text is the localized day
    # in California, which can be the one before `released_at`.
    released: Optional[str] = None
    released_at: Optional[datetime] = None
    updated: Optional[datetime] = None
    version: Optional[str] = None
    recent_changes: Optional[str] = None
    comments: List[str] = Field(default_factory=list)
    # `None` when the developer has not declared anything.
    data_safety: Optional[DataSafety] = None
    # Empty when the app needs none, and for the few that Google sends no list for.
    permissions: List[PermissionGroup] = Field(default_factory=list)
    signing_certificates: List[SigningCertificate] = Field(default_factory=list)
    # API levels, for example 36. `min_sdk` is `None` when it varies with the device.
    target_sdk: Optional[int] = None
    min_sdk: Optional[int] = None
    # All countries where the app is offered, as codes such as `us`.
    countries: List[str] = Field(default_factory=list)
    wear_os: Optional[WearOsSupport] = None
    # The version that Google Play offers in the requested country.
    pc_version: Optional[PcVersion] = None
    # For the apps where Google Play shows a position.
    chart_rank: Optional[ChartRank] = None
    # Google Play gives tags to games only, and not to all of them.
    tags: List[Tag] = Field(default_factory=list)
    # Localized parts of the content rating, for example `Violence, Blood` and
    # `Users Interact, In-App Purchases`.
    content_descriptors: Optional[str] = None
    interactive_elements: Optional[str] = None
    # `None` when children are no audience of the app.
    children: Optional[ChildrenAudience] = None
    # Whether the page has the badge for apps of a government.
    is_government: Optional[bool] = None
    # Whether the details come from the page of the website, which is read when Google
    # refuses the details call. The page has no `data_safety`, `signing_certificates`,
    # `countries`, `wear_os` and notes by teachers.
    from_web_page: bool = False


class ReviewAnswer(BaseModel):
    """Answer to a question that Google asks next to a review.

    It is a choice or a rating. Both are `None` when this version does not know it.
    """
    # Internal name of the question, which starts with `vaf_`.
    question: str
    choice: Optional[AnswerChoice] = None
    # From 1 to 5.
    rating: Optional[int] = None


class Review(BaseModel):
    id: str
    user_name: str
    user_image: Optional[HttpUrl] = None
    # Time of the last edit, or of the creation of an unedited review.
    date: Optional[datetime] = None
    score: int
    # Google keeps a title for few reviews.
    title: Optional[str] = None
    text: Optional[str] = None
    reply_date: Optional[datetime] = None
    reply_text: Optional[str] = None
    reply_author: Optional[str] = None
    version: Optional[str] = None
    thumbs_up: int = 0
    # `None` also for a device that this version does not know.
    device_type: Optional[DeviceType] = None
    # Whether Google marks the review as edited. The mark is not complete: a review
    # without it can have earlier versions too, which `review_history()` finds.
    edited: bool = False
    # Answers to the questions that Google asks next to a review.
    answers: List[ReviewAnswer] = Field(default_factory=list)


class ReviewVersion(BaseModel):
    """State of a review after its creation or after one of its edits.

    Google sends no replies and no helpful votes with it.
    """
    # About half of the histories have a date only for the current version, and a few
    # not even that.
    date: Optional[datetime] = None
    score: int
    title: Optional[str] = None
    # `None` for a version that has only a score.
    text: Optional[str] = None
    version: Optional[str] = None
    device_type: Optional[DeviceType] = None
    answers: List[ReviewAnswer] = Field(default_factory=list)


class Developer(BaseModel):
    """Profile of a developer who has a branded page on Google Play."""
    developer_id: str
    name: str
    store_url: HttpUrl
    website: Optional[HttpUrl] = None
    # Google does not translate it.
    description: Optional[str] = None
    icon: Optional[HttpUrl] = None
    header_image: Optional[HttpUrl] = None


class SitemapEntry(BaseModel):
    """A store page that a sitemap file lists."""
    url: HttpUrl
    kind: SitemapKind
    # For the kinds `APPLICATION` and `PC_GAME`.
    app_id: Optional[str] = None


class CategoryInfo(BaseModel):
    """A category in the menu of the store."""
    # Plain text for a category that this version does not know.
    category: Union[Category, str]
    # Localized.
    name: str
    # `Category.GAME` for a category of games, and `Category.FAMILY` for a theme of the
    # kids category.
    parent: Union[Category, str, None] = None


class HomeRow(BaseModel):
    """A row of apps on a page of the store."""
    # Localized.
    title: str
    # In the order of the store, at most 50. Empty when Google sends the row without any.
    apps: List[AppOverview] = Field(default_factory=list)
    # Page with the full list, when the row has one.
    more_url: Optional[HttpUrl] = None


class AppEvent(BaseModel):
    """An event, offer or major update that the page of an app announces."""
    id: str
    url: HttpUrl
    # `None` for a kind that this version does not know.
    kind: Optional[AppEventKind] = None
    # Localized name of the kind, for example `Major update`.
    kind_text: Optional[str] = None
    title: str
    description: Optional[str] = None
    # Can be in the future.
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    image: Optional[HttpUrl] = None


class EditorialStory(BaseModel):
    """A story by the editors of Google Play that features an app."""
    id: str
    url: HttpUrl
    # These texts are localized.
    title: str
    subtitle: Optional[str] = None
    # Name of the section, for example `From the editors`.
    label: Optional[str] = None
    image: Optional[HttpUrl] = None


class DeviceIntegration(BaseModel):
    kind: IntegrationKind
    # Localized, for example `Android Auto`.
    name: str


class DeviceDetails(BaseModel):
    """What the page of an app shows on one type of device.

    The rating is `None` when Google has none for the type. Google Play then shows the
    rating of phones, televisions or cars, which their own entries have.
    """
    device: DeviceType
    score: Optional[float] = None
    ratings: Optional[int] = None
    reviews: Optional[int] = None
    histogram: Optional[Dict[str, int]] = None
    # Without screenshots made for the type, these are those of a similar one. Google does
    # not mark that.
    screenshots: List[HttpUrl] = Field(default_factory=list)
    # Google leaves some of them out of a part of its answers, so a missing one proves
    # nothing.
    integrations: List[DeviceIntegration] = Field(default_factory=list)
