import asyncio

from google_play_scraper import DeviceType, GooglePlayClient


async def amain():
    client = GooglePlayClient()
    app_id = "com.mojang.minecraftpe"

    print("One star, written on a tablet:")
    reviews, _ = await client.areviews(app_id, num=5, score=1, device_type=DeviceType.TABLET)
    for review in reviews:
        print(f"  {review.date}: {(review.text or '')[:60]}")

    print("With the word 'update':")
    reviews, _ = await client.areviews(app_id, num=5, keyword="update")
    for review in reviews:
        print(f"  [{review.score}/5] {(review.text or '')[:60]}")

    if reviews:
        # A review can be read again by its ID.
        review = await client.areview(app_id, reviews[0].id)
        print(f"Versions of the review by {review.user_name}, newest first:")
        for version in await client.areview_history(app_id, review.id):
            print(f"  {version.date}: [{version.score}/5] {(version.text or '')[:60]}")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
