from google_play_scraper import AppCluster, GooglePlayClient


def main():
    client = GooglePlayClient()
    app_id = "com.mojang.minecraftpe"

    print("Similar games:")
    for app in client.similar(app_id, num=10):
        print(f"  {app.title} ({app.app_id})")

    print("More by the developer:")
    for app in client.similar(app_id, AppCluster.SAME_DEVELOPER):
        print(f"  {app.title} ({app.app_id})")


if __name__ == "__main__":
    main()
