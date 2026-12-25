from google_play_scraper import GooglePlayClient


def main():
    client = GooglePlayClient()
    app_id = "com.spotify.music"

    print("Events and offers:")
    for event in client.events(app_id):
        print(f"  {event.kind_text}: {event.title} (until {event.end})")

    print("Editorial stories:")
    for story in client.stories(app_id):
        print(f"  {story.title}: {story.url}")

    print("Devices:")
    for details in client.device_details(app_id):
        names = ", ".join(integration.name for integration in details.integrations)
        print(f"  {details.device}: {details.score} from {details.ratings} ratings. {names}")


if __name__ == "__main__":
    main()
