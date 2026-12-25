import asyncio

from google_play_scraper import AppCluster, GooglePlayClient


async def amain():
    client = GooglePlayClient()
    app_id = "com.mojang.minecraftpe"

    print("Similar games:")
    for app in await client.asimilar(app_id, num=10):
        print(f"  {app.title} ({app.app_id})")

    print("More by the developer:")
    for app in await client.asimilar(app_id, AppCluster.SAME_DEVELOPER):
        print(f"  {app.title} ({app.app_id})")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
