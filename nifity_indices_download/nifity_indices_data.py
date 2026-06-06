from pathlib import Path
import requests

BASE_DIR = Path("downloads")
BASE_DIR.mkdir(exist_ok=True)

headers = {
    "User-Agent": "Mozilla/5.0"
}

months = [
    "Jan", "Feb", "Mar", "Apr",
    "May", "Jun", "Jul", "Aug",
    "Sep", "Oct", "Nov", "Dec"
]

for year in range(2013, 2027):

    # Create year folder
    year_dir = BASE_DIR / str(year)
    year_dir.mkdir(exist_ok=True)

    for month in months:

        filename = f"indices_data{month}{year}.zip"

        url = (
            "https://www.niftyindices.com/"
            "Indices_-_Market_Capitalisation_and_Weightage/"
            f"{filename}"
        )

        try:
            filepath = year_dir / filename

            # Skip if already downloaded
            if filepath.exists():
                print(f"Already Exists: {filepath}")
                continue

            print(f"Downloading {filename}...")

            r = requests.get(
                url,
                headers=headers,
                timeout=60
            )

            if r.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(r.content)

                print(f"✓ Downloaded: {filepath}")

            else:
                print(f"✗ Not Found: {filename} ({r.status_code})")

        except Exception as e:
            print(f"✗ Failed: {filename} -> {e}")

print("Done")