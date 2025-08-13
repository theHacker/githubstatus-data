import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, FuncFormatter
from matplotlib.dates import MonthLocator, DateFormatter, YearLocator
import csv
from datetime import timedelta, datetime
from pathlib import Path
from typing import List
from urllib.request import Request, urlopen
import json
import re

MAX_PAGE = 100


def get_data_directory() -> Path:
    data_directory = Path("./data")
    data_directory.mkdir(exist_ok=True)
    return data_directory


def download_github_status_page(page: int, target_directory: Path) -> None:
    target_file = target_directory / f"page-{page}.json"
    if target_file.exists():
        print(f"Not downloading page {page}, {target_file} already exists.")
        return

    req = Request(f"https://www.githubstatus.com/history?page={page}")
    req.add_header("Accept", "application/json")

    with urlopen(req) as res, target_file.open('wb') as out:
        out.write(res.read())

    print(f"Downloaded page {page} as JSON to {target_file}.")


def download_github_status():
    data_directory = get_data_directory()
    for i in range(1, MAX_PAGE + 1):
        download_github_status_page(i, data_directory)


def read_data() -> List[dict]:
    data_directory = get_data_directory()

    data = []
    for page in range(1, MAX_PAGE + 1):
        json_file = data_directory / f"page-{page}.json"

        with json_file.open("r", encoding="utf-8") as f:
            data.append(json.load(f))

    print("All data read.")
    return data


def calc_incident_duration(incident: dict) -> timedelta:
    pattern = (
        r"(?:(\w+) <var data-var='date'>(\d+)</var>, )?<var data-var='time'>(\d+:\d+)</var>"
        r" - "
        r"(?:(\w+) <var data-var='date'>(\d+)</var>, )?<var data-var='time'>(\d+:\d+)</var>"
        r" UTC"
    )

    timestamp = incident['timestamp']
    match = re.fullmatch(pattern, timestamp)

    if not match:
        raise ValueError(f"Could not parse timestamp: '{timestamp}'")

    # Use any fix year, use leap year so we don't crash on Feb 29
    start = datetime.strptime(f"2004 {match[1]} {match[2]} {match[3]}", "%Y %b %d %H:%M")
    end = datetime.strptime(f"2004 {match[4] or match[1]} {match[5] or match[2]} {match[6]}", "%Y %b %d %H:%M")
    assert start.month <= end.month  # No year overflow

    return end - start


def format_seconds(total_seconds, _pos):
    days = int(total_seconds) // 86400
    total_seconds = total_seconds - days * 86400

    hours = int(total_seconds) // 3600
    total_seconds = total_seconds - hours * 3600

    minutes = int(total_seconds) // 60
    total_seconds = total_seconds - minutes * 60

    seconds = int(total_seconds) % 60

    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if seconds > 0:
        parts.append(f"{seconds}s")

    return " ".join(parts)


def generate_chart(csv_data: List[List[any]]) -> None:
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, layout='tight')
    fig.suptitle('GitHub Outages per Month', fontsize=14, fontweight='bold')

    # Cut headers
    csv_data = csv_data[1:]

    # No data before 2010
    csv_data = csv_data[112:]

    months = [datetime.strptime(row[0], "%B %Y") for row in csv_data]
    incidents_by_severity = {
        'Critical': [row[1] for row in csv_data],
        'Major': [row[2] for row in csv_data],
        'Minor': [row[3] for row in csv_data],
        'Maintenance': [row[4] for row in csv_data],
        '"None"': [row[5] for row in csv_data],
        'Other': [row[6] for row in csv_data],
    }
    colors = ['red', 'orange', 'gold', 'cyan', 'pink', 'gray']

    ax1.stackplot(months, incidents_by_severity.values(), labels=incidents_by_severity.keys(), colors=colors)
    ax1.margins(0)
    ax1.legend(ncols=3, fontsize='small')
    ax1.grid(which='major', axis='y', alpha=0.25)
    ax1.grid(which='major', axis='x', alpha=0.25, ls='--')
    ax1.grid(which='minor', axis='both', alpha=0.1)
    ax1.set_ylabel('Number of Incidents')
    ax1.yaxis.set_minor_locator(MultipleLocator(1))

    ax2.plot(months, [row[7] for row in csv_data], lw=1, color='green')
    ax2.margins(0)
    ax2.grid(which='major', axis='y', alpha=0.25)
    ax2.grid(which='major', axis='x', alpha=0.25, ls='--')
    ax2.grid(which='minor', axis='both', alpha=0.1)
    ax2.set_xlabel('Month')
    ax2.set_ylabel('Sum Outage')

    ax2.xaxis.set_major_locator(YearLocator(2))
    ax2.xaxis.set_major_formatter(DateFormatter("%Y"))
    ax2.xaxis.set_minor_locator(MonthLocator(bymonth=[1, 4, 7, 10]))
    ax2.yaxis.set_major_locator(MultipleLocator(24 * 60 * 60))
    ax2.yaxis.set_major_formatter(FuncFormatter(format_seconds))

    ms_bought_github = datetime(2018, 10, 26)
    third_largest_ddos_attack = datetime(2018, 2, 28)

    ax1.annotate("Micro$oft bought\nGitHub", xy=(ms_bought_github, 0),
                 xytext=(8, 190), textcoords='offset pixels',
                 fontsize='small', ha='left', color='blue')
    ax1.axvline(x=ms_bought_github, color='blue', lw=0.5)
    ax2.axvline(x=ms_bought_github, color='blue', lw=0.5)

    ax2.annotate("Largest DDoS attack ever\nup to this point", xy=(third_largest_ddos_attack, 20),
                 xytext=(-8, 200), textcoords='offset pixels',
                 fontsize='x-small', ha='right', color='red')
    ax1.axvline(x=third_largest_ddos_attack, color='red', lw=0.5)
    ax2.axvline(x=third_largest_ddos_attack, color='red', lw=0.5)

    png_file = "data/chart.png"
    plt.savefig(png_file, dpi=200)
    print(f"Generated chart in {png_file}.")


def analyze_data(data: List[dict]) -> None:
    # Structure incidents by month, we don't care about the rest
    months = [month for data_row in data for month in data_row['months']]

    # Analyze incidents (old to new) and collect into CSV data
    csv_data = [[
        "Month",
        "Critical incidents",
        "Major incidents",
        "Minor incidents",
        "Maintenances",
        "\"None\" incidents",
        "Other incidents",
        "Outage duration (Sum)",
        "Outage duration (Min)",
        "Outage duration (Max)",
        "Outage duration (Avg per day)"
    ]]

    for month in reversed(months):
        critical_count = 0
        major_count = 0
        minor_count = 0
        maintenance_count = 0
        none_count = 0
        other_count = 0
        incident_duration_sum = timedelta(0)
        incident_duration_min = timedelta.max
        incident_duration_max = timedelta.min
        for incident in month.get('incidents', []):
            match incident['impact']:
                case "critical":
                    critical_count = critical_count + 1
                case "major":
                    major_count = major_count + 1
                case "minor":
                    minor_count = minor_count + 1
                case "maintenance":
                    maintenance_count = maintenance_count + 1
                case "none":
                    none_count = none_count + 1
                case _:
                    other_count = other_count + 1

            incident_duration = calc_incident_duration(incident)
            incident_duration_sum = incident_duration_sum + incident_duration
            incident_duration_min = min(incident_duration_min, incident_duration)
            incident_duration_max = max(incident_duration_max, incident_duration)

        csv_data.append([
            f"{month['name']} {month['year']}",
            critical_count,
            major_count,
            minor_count,
            maintenance_count,
            none_count,
            other_count,
            incident_duration_sum.total_seconds(),
            0.0 if incident_duration_min == timedelta.max else incident_duration_min.total_seconds(),
            0.0 if incident_duration_max == timedelta.min else incident_duration_max.total_seconds(),
            incident_duration_sum.total_seconds() / month['days']
        ])

    # Write output CSV
    csv_file = get_data_directory() / "analysis.csv"
    with csv_file.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(csv_data)

    print(f"All done. Check the results in {csv_file}.")

    # Generate chart
    generate_chart(csv_data)


def main() -> None:
    download_github_status()
    data = read_data()
    analyze_data(data)


if __name__ == '__main__':
    main()
