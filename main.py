from pathlib import Path
from urllib.request import Request, urlopen

data_directory = Path("./data")
data_directory.mkdir(exist_ok=True)


def download_github_status_page(page: int) -> None:
    target_file = data_directory / f"page-{page}.json"
    if target_file.exists():
        print(f"Not downloading page {page}, {target_file} already exists.")
        return

    req = Request(f"https://www.githubstatus.com/history?page={page}")
    req.add_header("Accept", "application/json")

    with urlopen(req) as res, target_file.open('wb') as out:
        out.write(res.read())

    print(f"Downloaded page {page} as JSON to {target_file}.")


def download_github_status():
    for i in range(1, 101):
        download_github_status_page(i)


if __name__ == '__main__':
    download_github_status()
