from google_play_scraper import Category, GooglePlayClient, Promotion


def main():
    client = GooglePlayClient()

    print("Rows of the home page for games:")
    for row in client.home(Category.GAME, num=5):
        print(f"  {row.title}: {', '.join(app.title for app in row.apps[:3])}...")

    print("Games in pre-registration:")
    for app in client.promotion(Promotion.PRE_REGISTRATION_GAMES, num=5):
        print(f"  {app.title}")

    print("Categories of games:")
    for info in client.categories():
        if info.parent == Category.GAME:
            print(f"  {info.category}: {info.name}")


if __name__ == "__main__":
    main()
