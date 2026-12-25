from google_play_scraper import GooglePlayClient


def main():
    client = GooglePlayClient()

    # The numeric ID is in the app details.
    app = client.app("com.google.android.apps.maps")
    print(f"Developer: {app.developer} ({app.developer_id})")

    # Only developers with a branded page have a profile.
    profile = client.developer(app.developer_id)
    if profile:
        print(f"Website:   {profile.website}")

    for app in client.developer_apps(app.developer_id, num=10):
        print(f"  {app.title} ({app.app_id})")


if __name__ == "__main__":
    main()
