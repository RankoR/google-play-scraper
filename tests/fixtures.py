"""Answers shaped like those of Google Play, with invented content."""

import json


def put(root, path, value):
    """Sets a value at a path of indexes, fills the gaps with `None`, and returns the root."""
    *parents, last = path
    parent = root
    for key in parents:
        parent.extend([None] * (key + 1 - len(parent)))
        if parent[key] is None:
            parent[key] = []
        parent = parent[key]
    parent.extend([None] * (last + 1 - len(parent)))
    parent[last] = value
    return root


def data_safety_declaration():
    """Two types of collected data, of which one is shared too, and the practices.

    Every section fills one field, and the number of that field is the category.
    """
    required, optional = [None, None, None, 2, None, False], [None, None, None, 1, None, False]
    location = [[1, [[1, 5], None, None, optional]], [1, [[2], None, None, None, None, []]]]
    diagnostics = [[2, [[4], None, None, required]]]
    links = [[None, None, "https://example.test/delete-account"], [None, None, ""], False, False]
    return [True, [[None, None, [location]], [{"13": [diagnostics]}]], [True, False, links]]


def permission_groups():
    """Known groups, the group for other permissions, and permissions without a group."""
    location = [[None, "approximate location"], [None, "precise location"]]
    return [
        [["Location", None, location, ["location_on"]]],
        [["Other", None, [[None, "full network access"]], ["quiz"]]],
        [[None, "receive data from Internet"]],
    ]


def signing_certificate():
    """Digests of an invented certificate: 19 zero bytes with `ff`, and 32 times `ab`."""
    return [
        [["AAAAAAAAAAAAAAAAAAAAAAAAAP8"]],
        [["q6urq6urq6urq6urq6urq6urq6urq6urq6urq6urq6s"]],
    ]


def page_link(path):
    """The form in which Google Play sends a link to a page of the store."""
    return [None, None, None, None, [None, None, path]]


def tags():
    puzzle = page_link("/store/apps/category/GAME_PUZZLE")
    match_three = page_link("/store/search?q=Match+3+games&c=apps")
    return [
        [[["Puzzle", puzzle, "GAME_PUZZLE", "/m/example1"]]],
        [["Match 3", match_three, None, "/genome/example2"]],
    ]


def children_audience():
    ranges = [[3, page_link("/example")], [4, page_link("/example")]]
    return [2, "6-12", "Ages 6-12", "Approved by teachers for: Ages 6-12", None, None, 1, ranges]


def teacher_notes():
    return [
        ["Appropriate for", ["Ages 6-12"]],
        None,
        ["Learning", ["Numbers", "Letters"]],
        [["Content may vary", ["Made by users"]]],
    ]


def legal_info():
    address = "1 Example Way\nExample City"
    return ["Example Corp", ["legal@example.test"], [address], "+10000000002"]


def fold(message, keep):
    """Folds all fields after the first ones into one object, as Google often does."""
    tail = enumerate(message[keep:], start=keep + 1)
    return message[:keep] + [{str(number): value for number, value in tail if value is not None}]


def image(url):
    return [None, 2, [1080, 1920], [None, None, url]]


def app_record():
    """The complete record of an application."""
    root = []
    for path, value in [
        ([0, 0], "Example App"),
        ([71, 0], [signing_certificate()]),
        ([72, 0, 1], "Line one<br>Line two"),
        ([73, 0, 1], "Example summary"),
        ([13], ["1,000+", 1000, 5000]),
        ([51, 0], ["4.5", 4.5]),
        ([51, 1], [None, ["1", 1], ["2", 2], ["3", 3], ["4", 4], ["5", 5]]),
        ([51, 2, 1], 1234),
        ([51, 3, 1], 321),
        ([57, 0, 0, 0, 0, 1, 0], [1_990_000, "USD", "$1.99"]),
        ([18, 0], 2),
        ([19, 0], "$0.99 - $9.99 per item"),
        ([48, 0], "Contains ads"),
        ([94, 0, 0, 0, 0], "playpass_family"),
        ([140, 1], [[[36]], [[[24, "7.0"]]]]),
        ([140, 0, 0, 0], "1.0.0"),
        ([68, 0], "Example Developer"),
        ([68, 1, 4, 2], "/store/apps/developer?id=Example+Developer"),
        ([68, 2], "1000000000000000001"),
        ([69, 1, 0], "developer@example.test"),
        ([69, 0, 5, 2], "https://example.test/"),
        ([69, 2, 0], "Example address"),
        ([69, 3], "+10000000001"),
        ([69, 4], legal_info()),
        ([99, 0, 5, 2], "https://example.test/privacy"),
        ([74, 2], permission_groups()),
        ([79, 0, 0, 0], "Tools"),
        ([79, 0, 0, 2], "TOOLS"),
        ([95, 0], image("https://example.test/icon.png")),
        ([96, 0], image("https://example.test/header.png")),
        ([78, 0], [image("https://example.test/shot.png")]),
        ([100, 0, 0, 3, 2], "https://example.test/video.mp4"),
        ([9, 0], "Everyone"),
        ([10, 0], "January 1, 2020"),
        ([145, 0, 1, 0], 1_600_000_000),
        ([144, 1, 1], "Example changes"),
        ([160, 0], data_safety_declaration()),
        ([9, 2, 1], "Violence, Blood"),
        ([9, 3, 1], "Users Interact"),
        ([58], ["top free tools", [], "#12"]),
        ([111], children_audience()),
        ([116], teacher_notes()),
        ([118], tags()),
        ([168], [[1]]),
        ([84, 4], [["DE", "Germany"], ["US", "United States"]]),
        ([93], [None, False]),
        ([154, 0], [None, None, [1, True]]),
        ([186, 0], [["Memory:", "8 GB"], [None, "Example processor "]]),
    ]:
        put(root, path, value)
    return root


def html_data(**data):
    """A page of the website that embeds answers, such as `ds4=[...]`."""
    scripts = "".join(
        f"<script>AF_initDataCallback({{key: 'ds:{name[2:]}', hash: 'x', "
        f"data:{json.dumps(value)}, sideChannel: {{}}}});</script>"
        for name, value in data.items()
    )
    return f"<html>{scripts}</html>"


def app_html(record):
    return html_data(ds5=[None, [None, None, record]])


def batch_rpc(rpc_id, answers):
    """Answers to several calls in one request: a value or a status for each position."""
    rows = []
    for position, answer in answers.items():
        if isinstance(answer, int):
            rows.append(["wrb.fr", rpc_id, None, None, None, [answer], str(position)])
        else:
            rows.append(["wrb.fr", rpc_id, json.dumps(answer), None, None, None, str(position)])
    return json.dumps(rows)


def apps_rpc(*answers):
    """The answer of the details call: a record or a status for each application."""
    return batch_rpc("Ws7gDc", {
        position: answer if isinstance(answer, int) else [None, [None, None, answer]]
        for position, answer in enumerate(answers)
    })


def sale_offer(price=500_000, discount=75):
    """The price of an application during a sale, the same in records and cards."""
    offer = [None, [[price, "USD", "$0.50"], [1_990_000, "USD", "$1.99"], None, [discount]]]
    put(offer, [14], [[1_800_000_000], "Sale ends in 5 days"])
    return offer


def card(app_id, title="Example App", description="Example description"):
    """The short form of an application, used in lists."""
    root = []
    for path, value in [
        ([0], [app_id, 7]),
        ([1], image("https://example.test/icon.png")),
        ([3], title),
        ([4], ["4.2", 4.2]),
        ([8, 1, 0], [0, "USD", ""]),
        ([13, 1], description),
        ([14], "Example Developer"),
        ([2], [image("https://example.test/shot-1.png"), image("https://example.test/shot-2.png")]),
        ([5], "Tools"),
        ([12, 0, 0, 3, 2], "https://example.test/video"),
        ([15], "1,000+"),
        ([22], image("https://example.test/header.png")),
        ([24, 0], "Everyone"),
        ([29, 0], "$0.99 - $9.99 per item"),
    ]:
        put(root, path, value)
    return root


def search_section(cards, token=None):
    section = []
    put(section, [22, 0], [[entry] for entry in cards])
    if token:
        put(section, [22, 1, 3, 1], token)
    return section


def featured_section(record, app_id="com.example.featured", link_id=None):
    """A search section with one application above the ordinary results."""
    section = []
    put(section, [23, 16, 2], record)
    if app_id:
        put(section, [23, 16, 3], {"12": [[app_id, 7]]})
    if link_id:
        put(section, [23, 17, 0, 0, 4, 2], f"/store/apps/details?id={link_id}&hl=en")
    return section


def notice_section(text="No results for example"):
    section = []
    put(section, [25], [[[None, text], None, 1]])
    return section


def search_html(*sections):
    return html_data(ds4=[[None, list(sections)], ["TRACKING"]])


def search_rpc(*sections):
    return rpc("lGYRle", [[None, list(sections)], ["TRACKING"]])


def next_page_rpc(section):
    """A page after the first one, for every method with several pages."""
    return rpc("qnKhOb", [section])


def cluster(*app_ids, name=None, link="/store/apps/collection/cluster?gsr=X", token=None):
    """A group of applications. Unlike in a search, its cards have no wrapper."""
    section = []
    put(section, [21, 0], [card(app_id) for app_id in app_ids])
    put(section, [21, 1, 0], "Localized title")
    put(section, [21, 1, 2, 4, 2], link)
    if name:
        put(section, [3, 1, 0, 0], name)
    if token:
        put(section, [21, 1, 3, 1], token)
    return section


def similar_cluster(*app_ids, token=None):
    return cluster(*app_ids, name="similar_apps_APPLICATION", token=token)


def similar_rpc(*clusters):
    return rpc("ag2B9c", [None, [None, list(clusters), None, ["TRACKING"]]])


def developer_apps_rpc(*app_ids, token=None):
    return rpc("MRTdke", [[None, [cluster(*app_ids, link="", token=token)]]])


def developer_record():
    return [
        [put([], [5, 2], "https://example.test/")],
        [image("https://example.test/header.png")],
        [image("https://example.test/icon.png")],
        None,
        ["Example Developer"],
        [None, [None, "Apps &amp; games<br>for everyone"]],
    ]


def developer_rpc(record):
    item = ["1000000000000000001", 8]
    return rpc("Ws7gDc", [None, [{"12": [item], "13": record}]])


def rpc(rpc_id, answer):
    return json.dumps([["wrb.fr", rpc_id, json.dumps(answer), None, None, None, "generic"]])


def rejected_rpc(rpc_id, code):
    """A call that Google Play rejects, although the HTTP status is 200."""
    return json.dumps([["wrb.fr", rpc_id, None, None, None, [code], "generic"]])


# An answer without any entries has this form in place of its sections.
EMPTY_PAGE = [None, None, None, [], False, ["TRACKING"]]


def chart_rpc(cards):
    answer = []
    put(answer, [0, 1, 0, 28, 0], [[entry] for entry in cards])
    return rpc("vyAe2", answer)


def review_row(review_id="review-1", **changes):
    row = []
    for path, value in [
        ([0], review_id),
        ([1, 0], "Example User"),
        ([1, 1], image("https://example.test/user.png")),
        ([2], 5),
        ([3], "Example title"),
        ([4], "Example review"),
        ([5], [1_600_000_000, 0]),
        ([6], 7),
        ([7], ["Example Developer", "Example reply", [1_600_000_001, 0]]),
        ([10], "1.0.0"),
        ([12, 0], [["vaf_example", [1]], ["vaf_example_scale", None, [4]]]),
        ([14], [True, False]),
        ([16], 2),
    ]:
        put(row, path, value)
    for index, value in changes.items():
        put(row, [int(index[1:])], value)
    return row


def reviews_rpc(*rows, token="NEXT_REVIEWS"):
    return rpc("UsvDTd", [list(rows), [None, token]])


def app_row_rpc(rpc_id, *entries):
    """A row on the page of an application, such as its events."""
    section = [{"4": ["TRACKING"], "53": [list(entries), "Row"]}]
    return rpc(rpc_id, [None, [None, [section]]])


def event_list_rpc(*event_ids):
    entries = [put([], [2, 1], "Example event") for _ in event_ids]
    for entry, event_id in zip(entries, event_ids):
        put(entry, [7, 4, 2], f"/store/apps/eventdetails/{event_id}")
    return app_row_rpc("ZittHe", *entries)


def event(title="Example title", kind=(["now"],)):
    """The details of an event. `kind` has the field that tells its kind."""
    entry = []
    for path, value in [
        ([1], [title, "Example <3 description"]),
        ([2, 1, 0], [[1_600_000_000], [1_600_003_600]]),
        ([3], ["Example kind", kind]),
        ([4, 0], image("https://example.test/event.png")),
    ]:
        put(entry, path, value)
    return [[None, [[{"36": [None, None, None, None, entry]}]]]]


def missing_event(link="/store/apps/eventdetails/notfound"):
    """The answer for an event that no longer exists."""
    return put([], [1, 4, 2], link)


def events_rpc(*answers):
    """Answers to the calls of a batch, in order: an event or a status."""
    return batch_rpc("QegzEc", dict(enumerate(answers)))


def story(link="/store/apps/editorial?id=mc_example"):
    entry = []
    for path, value in [
        ([2, 1], "Example &amp; title"),
        ([3, 1], "Example subtitle"),
        ([4], image("https://example.test/story.png")),
        ([6], "Example label"),
        ([7, 4, 2], link),
    ]:
        put(entry, path, value)
    return entry


def promotion_rpc(section):
    return rpc("WY8VIe", [None, [None, [section]]])


def home_row(title, *app_ids):
    return put(cluster(*app_ids), [21, 1, 0], title)


def home_chart_block():
    """The section of a store page that links the charts."""
    return put([], [27, 3], "Top charts")


def home_rpc(*sections, token=None, rpc_id="w3QCWb"):
    page = [None, list(sections), None, [None, token], False, ["TRACKING"]]
    return rpc(rpc_id, [page])


def menu_link(path, name):
    return [6, [path, name, None, None, None, False], name]


def categories_rpc():
    """The menu of the store, with the categories between other groups."""
    category = "/store/apps/category/"
    applications = [
        menu_link(f"{category}ART_AND_DESIGN", "Art & Design"),
        menu_link(f"{category}FUTURE_CATEGORY", "Future"),
        menu_link("/store/appstores", "Other stores"),
    ]
    games = [menu_link(f"{category}GAME_ACTION", "Action")]
    kids = [
        menu_link(f"{category}FAMILY?age=AGE_RANGE1", "Ages up to 5"),
        menu_link(f"{category}FAMILY_PRETEND", "Pretend Play"),
    ]
    sections = [
        [5, None, None, applications, "no-heading"],
        [5, [f"{category}GAME", "Games"], "Games", games],
        [5, [f"{category}FAMILY", "Kids"], "Kids", kids],
    ]
    groups = [
        [1, ["/store/apps", "Home"]],
        [2, None, "Categories", sections],
        [8, None, None, [[4, ["/settings", "Settings"], ""]]],
    ]
    return rpc("KT5WVe", [[None, groups, True]])


def robots_txt(*names):
    lines = [f"Sitemap: https://play.google.com/sitemaps/{name}\n" for name in names]
    return "User-agent: *\nDisallow: /_\nAllow: /store/\n\n" + "".join(lines)


def sitemap_index_xml(*addresses):
    items = "".join(f"<sitemap><loc>{address}</loc></sitemap>" for address in addresses)
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    return (
        "<?xml version='1.0' encoding='UTF-8'?>"
        f"<sitemapindex xmlns='{namespace}'>{items}</sitemapindex>"
    )


def sitemap_xml(*addresses):
    """A sitemap file, which has language links for each page."""
    items = "".join(
        f"<url><loc>{address}</loc>"
        f"<xhtml:link rel='alternate' hreflang='de-de' href='{address}'/></url>"
        for address in addresses
    )
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    return (
        "<?xml version='1.0' encoding='UTF-8'?>"
        f"<urlset xmlns='{namespace}' xmlns:xhtml='http://www.w3.org/1999/xhtml'>{items}</urlset>"
    )


def review_rpc(*rows):
    """The answer to a call for one review or for its history."""
    return rpc("oCPfdb", [list(rows)])


def suggestions_rpc(*terms):
    return rpc("IJ4APc", [[[[term] for term in terms]]])


# Google adds these numbers to some answers: how long a browser may keep them.
LIFETIME = [[None, [[1800], None, [72000]]]]

# What each call answers when there is nothing, in the exact form of Google. Their page is
# empty, and the only texts in them are for the statistics of Google.
EMPTY_ANSWERS = {
    "vyAe2": [EMPTY_PAGE],
    "lGYRle": [EMPTY_PAGE, ["TRACKING"], None, []],
    "ag2B9c": [None, EMPTY_PAGE],
    "MRTdke": [EMPTY_PAGE],
    "WY8VIe": [None, EMPTY_PAGE],
    "w3QCWb": [[None, None, None, [], True, ["TRACKING"]]],
    "di6f4": [EMPTY_PAGE],
    "ZittHe": [None, EMPTY_PAGE],
    "yowZ5": [None, EMPTY_PAGE],
    "IJ4APc": [[None, ["TRACKING"], LIFETIME]],
    "UsvDTd": [],
    "oCPfdb": [None, None, LIFETIME],
}


def empty_rpc(rpc_id):
    return rpc(rpc_id, EMPTY_ANSWERS[rpc_id])


def pageless_rpc(token, rpc_id="w3QCWb"):
    """A page of a store without rows, which only leads to the next page."""
    return rpc(rpc_id, [[None, None, None, [None, token], False, ["TRACKING"]]])


def notices(*texts):
    """A search section with messages, such as `No results for example`."""
    return put([], [25], [[[[None, text], None, 1] for text in texts]])


def no_results_html(*sections):
    """The search page of the website for a term without results."""
    page = [None, list(sections), None, [], 0, ["TRACKING"]]
    return html_data(ds4=[page, ["TRACKING"], None, []])
