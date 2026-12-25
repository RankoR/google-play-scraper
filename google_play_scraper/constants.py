from enum import StrEnum


class Category(StrEnum):
    GAME = "GAME"
    FAMILY = "FAMILY"
    APPLICATION = "APPLICATION"
    AI_GLASSES = "AI_GLASSES"
    ANDROID_WEAR = "ANDROID_WEAR"
    ART_AND_DESIGN = "ART_AND_DESIGN"
    AUTO_AND_VEHICLES = "AUTO_AND_VEHICLES"
    BEAUTY = "BEAUTY"
    BOOKS_AND_REFERENCE = "BOOKS_AND_REFERENCE"
    BUSINESS = "BUSINESS"
    COMICS = "COMICS"
    COMMUNICATION = "COMMUNICATION"
    DATING = "DATING"
    EDUCATION = "EDUCATION"
    ENTERTAINMENT = "ENTERTAINMENT"
    EVENTS = "EVENTS"
    FINANCE = "FINANCE"
    FOOD_AND_DRINK = "FOOD_AND_DRINK"
    HEALTH_AND_FITNESS = "HEALTH_AND_FITNESS"
    HOUSE_AND_HOME = "HOUSE_AND_HOME"
    LIBRARIES_AND_DEMO = "LIBRARIES_AND_DEMO"
    LIFESTYLE = "LIFESTYLE"
    MAPS_AND_NAVIGATION = "MAPS_AND_NAVIGATION"
    MEDICAL = "MEDICAL"
    MUSIC_AND_AUDIO = "MUSIC_AND_AUDIO"
    NEWS_AND_MAGAZINES = "NEWS_AND_MAGAZINES"
    PARENTING = "PARENTING"
    PERSONALIZATION = "PERSONALIZATION"
    PHOTOGRAPHY = "PHOTOGRAPHY"
    PRODUCTIVITY = "PRODUCTIVITY"
    SHOPPING = "SHOPPING"
    SOCIAL = "SOCIAL"
    SPORTS = "SPORTS"
    TOOLS = "TOOLS"
    TRAVEL_AND_LOCAL = "TRAVEL_AND_LOCAL"
    VIDEO_PLAYERS = "VIDEO_PLAYERS"
    WATCH_FACE = "WATCH_FACE"
    WEATHER = "WEATHER"
    GAME_ACTION = "GAME_ACTION"
    GAME_ADVENTURE = "GAME_ADVENTURE"
    GAME_ARCADE = "GAME_ARCADE"
    GAME_BOARD = "GAME_BOARD"
    GAME_CARD = "GAME_CARD"
    GAME_CASINO = "GAME_CASINO"
    GAME_CASUAL = "GAME_CASUAL"
    GAME_EDUCATIONAL = "GAME_EDUCATIONAL"
    GAME_MUSIC = "GAME_MUSIC"
    GAME_PUZZLE = "GAME_PUZZLE"
    GAME_RACING = "GAME_RACING"
    GAME_ROLE_PLAYING = "GAME_ROLE_PLAYING"
    GAME_SIMULATION = "GAME_SIMULATION"
    GAME_SPORTS = "GAME_SPORTS"
    GAME_STRATEGY = "GAME_STRATEGY"
    GAME_TRIVIA = "GAME_TRIVIA"
    GAME_WORD = "GAME_WORD"
    FAMILY_ACTION = "FAMILY_ACTION"
    FAMILY_BRAINGAMES = "FAMILY_BRAINGAMES"
    FAMILY_CREATE = "FAMILY_CREATE"
    FAMILY_EDUCATION = "FAMILY_EDUCATION"
    FAMILY_MUSICVIDEO = "FAMILY_MUSICVIDEO"
    FAMILY_PRETEND = "FAMILY_PRETEND"
    ANDROID_AUTO = "ANDROID_AUTO_PROJECTED"


class Collection(StrEnum):
    TOP_FREE = "topselling_free"
    TOP_PAID = "topselling_paid"
    GROSSING = "topgrossing"
    TOP_NEW_FREE = "topselling_new_free"
    TOP_NEW_PAID = "topselling_new_paid"
    TRENDING = "movers_shakers"


class Sort(StrEnum):
    NEWEST = "2"
    RATING = "3"
    HELPFULNESS = "1"


class Age(StrEnum):
    FIVE_UNDER = "AGE_RANGE1"
    SIX_EIGHT = "AGE_RANGE2"
    NINE_UP = "AGE_RANGE3"


class Availability(StrEnum):
    """Whether an application can be installed in the requested country."""
    AVAILABLE = "available"
    # Announced, and nobody can install it yet.
    PRE_REGISTRATION = "pre_registration"
    # The page exists, but the application is not offered.
    UNAVAILABLE = "unavailable"


class DataCategory(StrEnum):
    """Category of declared data."""
    PERSONAL_INFO = "personal_info"
    FINANCIAL_INFO = "financial_info"
    LOCATION = "location"
    MESSAGES = "messages"
    PHOTOS_AND_VIDEOS = "photos_and_videos"
    AUDIO = "audio"
    FILES_AND_DOCS = "files_and_docs"
    HEALTH_AND_FITNESS = "health_and_fitness"
    CONTACTS = "contacts"
    CALENDAR = "calendar"
    DEVICE_OR_OTHER_IDS = "device_or_other_ids"
    APP_INFO_AND_PERFORMANCE = "app_info_and_performance"
    APP_ACTIVITY = "app_activity"
    WEB_BROWSING = "web_browsing"
    # A value that this version does not know.
    UNKNOWN = "unknown"


class DataType(StrEnum):
    """Type of declared data."""
    NAME = "name"
    EMAIL_ADDRESS = "email_address"
    ADDRESS = "address"
    PHONE_NUMBER = "phone_number"
    RACE_AND_ETHNICITY = "race_and_ethnicity"
    POLITICAL_OR_RELIGIOUS_BELIEFS = "political_or_religious_beliefs"
    SEXUAL_ORIENTATION = "sexual_orientation"
    OTHER_PERSONAL_INFO = "other_personal_info"
    USER_IDS = "user_ids"
    PAYMENT_INFO = "payment_info"
    PURCHASE_HISTORY = "purchase_history"
    CREDIT_SCORE = "credit_score"
    OTHER_FINANCIAL_INFO = "other_financial_info"
    APPROXIMATE_LOCATION = "approximate_location"
    PRECISE_LOCATION = "precise_location"
    EMAILS = "emails"
    SMS_OR_MMS = "sms_or_mms"
    OTHER_IN_APP_MESSAGES = "other_in_app_messages"
    PHOTOS = "photos"
    VIDEOS = "videos"
    VOICE_OR_SOUND_RECORDINGS = "voice_or_sound_recordings"
    MUSIC_FILES = "music_files"
    OTHER_AUDIO_FILES = "other_audio_files"
    FILES_AND_DOCS = "files_and_docs"
    HEALTH_INFO = "health_info"
    FITNESS_INFO = "fitness_info"
    CONTACTS = "contacts"
    CALENDAR_EVENTS = "calendar_events"
    DEVICE_OR_OTHER_IDS = "device_or_other_ids"
    CRASH_LOGS = "crash_logs"
    DIAGNOSTICS = "diagnostics"
    OTHER_PERFORMANCE_DATA = "other_performance_data"
    OTHER_USER_CONTENT = "other_user_content"
    OTHER_ACTIONS = "other_actions"
    APP_INTERACTIONS = "app_interactions"
    IN_APP_SEARCH_HISTORY = "in_app_search_history"
    INSTALLED_APPS = "installed_apps"
    WEB_BROWSING_HISTORY = "web_browsing_history"
    # A value that this version does not know.
    UNKNOWN = "unknown"


class DataPurpose(StrEnum):
    """Purpose of the collection or sharing of data."""
    APP_FUNCTIONALITY = "app_functionality"
    ANALYTICS = "analytics"
    DEVELOPER_COMMUNICATIONS = "developer_communications"
    FRAUD_PREVENTION_SECURITY_AND_COMPLIANCE = "fraud_prevention_security_and_compliance"
    ADVERTISING_OR_MARKETING = "advertising_or_marketing"
    PERSONALIZATION = "personalization"
    ACCOUNT_MANAGEMENT = "account_management"
    # A value that this version does not know.
    UNKNOWN = "unknown"


class WearOsSupport(StrEnum):
    """Kind of support for watches with Wear OS."""
    # The application has a version for watches.
    APP = "app"
    WATCH_FACE = "watch_face"


class AppCluster(StrEnum):
    """Group of apps that Google Play shows with an app."""
    SIMILAR = "similar"
    SAME_DEVELOPER = "same_developer"


class DeviceType(StrEnum):
    PHONE = "phone"
    TABLET = "tablet"
    WATCH = "watch"
    CHROMEBOOK = "chromebook"
    TV = "tv"
    # A car with Android Automotive.
    CAR = "car"
    # A Windows computer with Google Play Games on PC.
    PC = "pc"
    # A headset or glasses with Android XR.
    XR = "xr"


class ReviewSentiment(StrEnum):
    """General opinion of a reviewer, as selected by Google.

    Google leaves many reviews out of both groups, mostly short ones.
    """
    POSITIVE = "positive"
    CRITICAL = "critical"


class AnswerChoice(StrEnum):
    YES = "yes"
    NO = "no"
    NOT_SURE = "not_sure"


class SitemapKind(StrEnum):
    """Kind of a store page in a sitemap."""
    APPLICATION = "application"
    # A game in the store section for Windows computers.
    PC_GAME = "pc_game"
    BOOK = "book"
    AUDIOBOOK = "audiobook"
    # A series of books or audiobooks.
    SERIES = "series"
    # A list of books, such as the volumes of a series.
    BOOK_LIST = "book_list"
    # A person, such as the author of a book.
    AUTHOR = "author"
    # An editorial story about apps.
    EDITORIAL = "editorial"
    # An event or offer of an app.
    EVENT = "event"
    # A page of a kind that this version does not know.
    OTHER = "other"


class Promotion(StrEnum):
    """List of apps that Google puts together for the store.

    Google does not document these IDs and can drop or rename them at any time; such a
    promotion is then an empty list. The website has more of them in links of the form
    `https://play.google.com/store/apps/collection/<ID>`.
    """
    PRE_REGISTRATION_GAMES = "promotion_3000000d51_pre_registration_games"
    EARLY_ACCESS_GAMES = "promotion_30029b2_earlyaccessgames"
    TABLET_APPS = "promotion_beto_tablet_featured_apps"
    CHROMEBOOK_APPS = "promotion_apps_all_chrome_catchall_cluster_09022022"
    WATCH_APPS = "promotion_300309f_wearos_essentials"
    WATCH_FACES = "promotion_apps_home_wear_category_page_new_and_trending_watch_faces"
    CAR_STREAMING = "promotion_android_auto_embedded_streaming"
    TV_GAMES = "promotion_300177e_ATV_smerch_games"
    PC_GAMES = "promotion_battlestar_featured_games"


class AppEventKind(StrEnum):
    # Something that happens in the app for a limited time.
    EVENT = "event"
    # A price reduction or another offer.
    OFFER = "offer"
    # New content or functions in the app.
    MAJOR_UPDATE = "major_update"


class IntegrationKind(StrEnum):
    """Feature that connects an app with a device or its system."""
    # Small displays on a watch face.
    COMPLICATIONS = "complications"
    # Widgets on the home screen.
    WIDGETS = "widgets"
    # Use on the display of a car.
    ANDROID_AUTO = "android_auto"
    # Controllers of an XR headset, which the app can do without.
    OPTIONAL_CONTROLLERS = "optional_controllers"
    GAMEPAD = "gamepad"
    # Exchange of data with Health Connect.
    HEALTH_CONNECT = "health_connect"
    # Use with smart glasses.
    GLASSES = "glasses"
    WATCH_WIDGETS = "watch_widgets"
    # Use with a keyboard and a trackpad.
    KEYBOARD = "keyboard"
    # A value that this version does not know.
    UNKNOWN = "unknown"
