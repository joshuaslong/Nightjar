"""Hourly weather history for the N-002 flyable-day count: where it comes from and how it is read.

Two public archives, both free and without a key:

- ERA5, the European reanalysis, through Open-Meteo's archive: sunlight on a level surface,
  wind at 10 m and 100 m, gusts, rain, temperature and pressure, every hour on a 0.25 degree grid.
- NASA POWER's satellite-derived sunlight for one year, as a check on ERA5's.
- Airport weather reports (METAR) through the Iowa Environmental Mesonet: thunderstorms, measured
  gusts and rain as an observer or the automatic station reported them.

`python -m quav.n002_flydays_data out/flydays` downloads both for every site into that folder.
The files are not stored in the repository.
"""
import csv
import gzip
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

FIRST_YEAR, LAST_YEAR = 2016, 2025
CHECK_YEAR = 2023             # one year of NASA's satellite sunlight, to check ERA5's against
KNOT = 0.514444
ERA5_FIELDS = ("temperature_2m", "surface_pressure", "precipitation", "wind_speed_10m",
               "wind_speed_100m", "wind_gusts_10m", "shortwave_radiation")


@dataclass(frozen=True)
class Site:
    key: str
    name: str
    latitude: float
    longitude: float
    airport: str                  # the reporting station, without the leading K
    why: str


SITES = (
    Site("yuma", "Yuma, Arizona", 32.657, -114.606, "NYL",
         "Low desert at the west end of the border. The driest and sunniest of the three, with "
         "the Army's Yuma Proving Ground next door, which takes private customers."),
    Site("huachuca", "Fort Huachuca / Sierra Vista, Arizona", 31.588, -110.344, "FHU",
         "High desert about 25 km from the border, on an Army post with its own restricted airspace. In the "
         "middle of the summer thunderstorm belt."),
    Site("lascruces", "Las Cruces, New Mexico", 32.289, -106.922, "LRU",
         "High desert about 60 km from the border. Home of the New Mexico State University test site, "
         "one of the FAA's unmanned-aircraft test sites. Known for spring wind."),
)


def _get(url: str, tries: int = 5) -> bytes:
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "quav"}),
                                        timeout=300) as r:
                return r.read()
        except Exception:                                   # noqa: BLE001 - retry any network error
            if i == tries - 1:
                raise
            time.sleep(5 * 2**i)
    raise RuntimeError("unreachable")


def download(out: Path, sites=SITES, first=FIRST_YEAR, last=LAST_YEAR) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for s in sites:
        era = out / f"{s.key}_era5.json.gz"
        if not era.exists():
            q = urllib.parse.urlencode({
                "latitude": s.latitude, "longitude": s.longitude, "start_date": f"{first}-01-01",
                "end_date": f"{last}-12-31", "hourly": ",".join(ERA5_FIELDS),
                "wind_speed_unit": "ms", "timezone": "GMT", "models": "era5"})
            era.write_bytes(gzip.compress(_get("https://archive-api.open-meteo.com/v1/archive?" + q)))
            time.sleep(5)
        sat = out / f"{s.key}_power_{CHECK_YEAR}.json.gz"
        if not sat.exists():
            q = urllib.parse.urlencode({
                "parameters": "ALLSKY_SFC_SW_DWN", "community": "RE", "longitude": s.longitude,
                "latitude": s.latitude, "start": f"{CHECK_YEAR}0101", "end": f"{CHECK_YEAR}1231",
                "format": "JSON", "time-standard": "UTC"})
            sat.write_bytes(gzip.compress(_get("https://power.larc.nasa.gov/api/temporal/hourly/point?" + q)))
        for year in range(first, last + 1):
            f = out / f"{s.key}_metar_{year}.csv.gz"
            if f.exists():
                continue
            q = (f"station={s.airport}&data=sknt&data=gust&data=wxcodes&data=p01i&data=peak_wind_gust"
                 f"&year1={year}&month1=1&day1=1&year2={year + 1}&month2=1&day2=1&tz=Etc/UTC"
                 "&format=onlycomma&latlon=no&missing=M&trace=T&report_type=3&report_type=4")
            f.write_bytes(gzip.compress(_get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + q)))
            time.sleep(3)


@dataclass
class Weather:
    """One site, one row per hour in UTC. Lists are the same length."""
    site: Site
    elevation_m: float
    start: datetime               # the first hour, UTC
    sun_w_m2: list                # on a level surface, mean over the hour before each stamp
    wind10_ms: list
    wind100_ms: list
    gust_ms: list                 # the larger of ERA5's and the airport's
    gust_era5_ms: list
    gust_airport_ms: list         # 0 where the airport reported no gust
    rain_mm: list                 # ERA5
    temp_c: list
    density: list                 # air density over sea-level standard
    thunder: list                 # airport reported a thunderstorm, at or near the field
    wet: list                     # airport reported rain, drizzle, snow or hail falling
    reported: list                # the airport sent at least one report that hour

    def __len__(self) -> int:
        return len(self.sun_w_m2)

    def time(self, i: int) -> datetime:
        return self.start + timedelta(hours=i)


WET_CODES = ("RA", "DZ", "SN", "GR", "GS", "PL", "SG", "IC", "UP", "FZ")


def load(folder: Path, s: Site, first=FIRST_YEAR, last=LAST_YEAR) -> Weather:
    d = json.loads(gzip.decompress((folder / f"{s.key}_era5.json.gz").read_bytes()))
    h = d["hourly"]
    start = datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc)
    n = len(h["time"])

    def col(name):
        v, last_good = [], 0.0
        for x in h[name]:
            last_good = last_good if x is None else float(x)
            v.append(last_good)
        return v

    temp, press = col("temperature_2m"), col("surface_pressure")
    density = [p * 100.0 / (287.05 * (t + 273.15)) / 1.225 for p, t in zip(press, temp)]
    gust_era5 = col("wind_gusts_10m")
    gust_airport = [0.0] * n
    thunder, wet, reported = [False] * n, [False] * n, [False] * n
    for year in range(first, last + 1):
        f = folder / f"{s.key}_metar_{year}.csv.gz"
        for r in csv.DictReader(gzip.decompress(f.read_bytes()).decode().splitlines()):
            t = datetime.strptime(r["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
            i = math.ceil((t - start).total_seconds() / 3600.0)      # the hour ending at or after it
            if not 0 <= i < n:
                continue
            reported[i] = True
            wx = r["wxcodes"]
            if "TS" in wx:
                thunder[i] = True
            if any(c in wx for c in WET_CODES):
                wet[i] = True
            for k in ("gust", "peak_wind_gust"):
                if r[k] not in ("M", ""):
                    gust_airport[i] = max(gust_airport[i], float(r[k]) * KNOT)
    return Weather(s, float(d["elevation"]), start, col("shortwave_radiation"), col("wind_speed_10m"),
                   col("wind_speed_100m"), [max(a, b) for a, b in zip(gust_era5, gust_airport)], gust_era5,
                   gust_airport, col("precipitation"), temp, density, thunder, wet, reported)


def satellite_sun_ratio(folder: Path, w: Weather) -> float:
    """ERA5 sunlight over NASA POWER's satellite-derived sunlight, summed over CHECK_YEAR."""
    d = json.loads(gzip.decompress((folder / f"{w.site.key}_power_{CHECK_YEAR}.json.gz").read_bytes()))
    sat = d["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    i0 = round((datetime(CHECK_YEAR, 1, 1, tzinfo=timezone.utc) - w.start).total_seconds() / 3600.0)
    pairs = [(w.sun_w_m2[i0 + k], v) for k, (_, v) in enumerate(sorted(sat.items())) if v >= 0.0]
    return sum(a for a, _ in pairs) / sum(b for _, b in pairs)


if __name__ == "__main__":
    download(Path(sys.argv[1] if len(sys.argv) > 1 else "out/flydays"))
