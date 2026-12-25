import asyncio

from google_play_scraper import GooglePlayClient


async def amain():
    # Each file is a download of about 250 KB, so limit the rate when you read many.
    client = GooglePlayClient(throttle_requests_per_second=2)

    files = await client.asitemap_index()
    print(f"{len(files)} files list the whole catalogue")

    for page in await client.asitemap(files[0]):
        if page.app_id:
            print(f"  {page.kind}: {page.app_id}")


def main():
    asyncio.run(amain())


if __name__ == "__main__":
    main()
