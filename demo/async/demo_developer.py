import asyncio

from google_play_scraper import GooglePlayClient


async def amain():
    client = GooglePlayClient()

    # The numeric ID is in the app details.
    app = await client.aapp("com.google.android.apps.maps")
    print(f"Developer: {app.developer} ({app.developer_id})")

    # Only developers with a branded page have a profile.
    profile = await client.adeveloper(app.developer_id)
    if profile:
        print(f"Website:   {profile.website}")

    for app in await client.adeveloper_apps(app.developer_id, num=10):
        print(f"  {app.title} ({app.app_id})")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
