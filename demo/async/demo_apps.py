import asyncio

from google_play_scraper import GooglePlayClient, GooglePlayError


async def amain():
    client = GooglePlayClient()
    app_ids = ["com.spotify.music", "com.example.missing.app", "com.mojang.minecraftpe"]

    # One request for up to 50 apps. A missing app is an error in its place.
    results = await client.aapps(app_ids)

    for app_id, app in zip(app_ids, results):
        if isinstance(app, GooglePlayError):
            print(f"{app_id}: {app}")
        else:
            print(f"{app_id}: {app.title} {app.version}, target SDK {app.target_sdk}")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
