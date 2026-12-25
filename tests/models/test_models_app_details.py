import unittest

from pydantic import ValidationError

from google_play_scraper.models import AppDetails


class ModelsAppDetailsTest(unittest.TestCase):

    def test_defaults_on_minimal_instantiation(self):
        model = AppDetails(app_id="com.example.app", title="Example App")

        # Inherited required fields
        self.assertEqual(model.app_id, "com.example.app")
        self.assertEqual(model.title, "Example App")

        # Key defaults
        self.assertIsNone(model.description)
        self.assertIsNone(model.description_html)
        self.assertIsNone(model.installs)
        self.assertIsNone(model.min_installs)
        self.assertIsNone(model.max_installs)
        self.assertIsNone(model.ratings)
        self.assertIsNone(model.reviews)
        self.assertIsNone(model.histogram)
        self.assertIsNone(model.price)
        self.assertIsNone(model.available)
        self.assertFalse(model.offers_iap)
        self.assertIsNone(model.android_version)

        # Collections default factories
        self.assertEqual(model.screenshots, [])

        # Optional None defaults (spot-check a few)
        self.assertIsNone(model.currency)
        self.assertIsNone(model.developer_email)
        self.assertIsNone(model.developer_website)
        self.assertIsNone(model.privacy_policy)
        self.assertIsNone(model.header_image)
        self.assertIsNone(model.video)
        self.assertIsNone(model.updated)

    def test_an_invalid_number_is_an_error_and_never_zero(self):
        for field in ("min_installs", "max_installs", "ratings", "reviews", "score", "price"):
            for value in ("N/A", "", "free", "1,234+", []):
                with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                    AppDetails(app_id="id", title="t", **{field: value})

    def test_url_fields_validation_accept_valid_and_reject_invalid(self):
        # Accept valid http(s) URLs
        valid = AppDetails(
            app_id="id",
            title="t",
            icon="https://example.com/icon.png",
            developer_website="https://example.com",
            privacy_policy="http://example.com/privacy",
            header_image="https://example.com/header.jpg",
            screenshots=[
                "https://example.com/s1.png",
                "http://example.com/s2.png",
            ],
            video="https://cdn.example.com/video.mp4",
        )

        self.assertTrue(str(valid.icon).startswith("https://"))
        self.assertTrue(str(valid.developer_website).startswith("https://"))
        self.assertTrue(str(valid.privacy_policy).startswith("http"))
        self.assertEqual(len(valid.screenshots), 2)
        self.assertTrue(all(str(u).startswith("http") for u in valid.screenshots))
        self.assertTrue(str(valid.video).startswith("https://"))

        # Reject invalid URLs
        with self.assertRaises(ValidationError):
            AppDetails(app_id="id", title="t", icon="not-a-url")

        with self.assertRaises(ValidationError):
            AppDetails(app_id="id", title="t", developer_website="ftp://example.com")

        with self.assertRaises(ValidationError):
            AppDetails(app_id="id", title="t", privacy_policy="//relative/path")

        with self.assertRaises(ValidationError):
            AppDetails(app_id="id", title="t", screenshots=["https://ok", "bad-url"])


if __name__ == "__main__":
    unittest.main()
