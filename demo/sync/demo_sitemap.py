from google_play_scraper import GooglePlayClient


def main():
    # Each file is a download of about 250 KB, so limit the rate when you read many.
    client = GooglePlayClient(throttle_requests_per_second=2)

    files = client.sitemap_index()
    print(f"{len(files)} files list the whole catalogue")

    for page in client.sitemap(files[0]):
        if page.app_id:
            print(f"  {page.kind}: {page.app_id}")


if __name__ == "__main__":
    main()
