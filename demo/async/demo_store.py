import asyncio

from google_play_scraper import Category, GooglePlayClient, Promotion


async def amain():
    client = GooglePlayClient()

    print("Rows of the home page for games:")
    for row in await client.ahome(Category.GAME, num=5):
        print(f"  {row.title}: {', '.join(app.title for app in row.apps[:3])}...")

    print("Games in pre-registration:")
    for app in await client.apromotion(Promotion.PRE_REGISTRATION_GAMES, num=5):
        print(f"  {app.title}")

    print("Categories of games:")
    for info in await client.acategories():
        if info.parent == Category.GAME:
            print(f"  {info.category}: {info.name}")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
