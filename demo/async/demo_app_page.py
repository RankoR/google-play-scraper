import asyncio

from google_play_scraper import GooglePlayClient


async def amain():
    client = GooglePlayClient()
    app_id = "com.spotify.music"

    print("Events and offers:")
    for event in await client.aevents(app_id):
        print(f"  {event.kind_text}: {event.title} (until {event.end})")

    print("Editorial stories:")
    for story in await client.astories(app_id):
        print(f"  {story.title}: {story.url}")

    print("Devices:")
    for details in await client.adevice_details(app_id):
        names = ", ".join(integration.name for integration in details.integrations)
        print(f"  {details.device}: {details.score} from {details.ratings} ratings. {names}")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
