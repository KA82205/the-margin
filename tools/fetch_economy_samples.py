"""One-off: the Survey of Professional Forecasters' median forecasts and three FRED series, into samples/economy/."""
import os, sys, time, urllib.request
OUT = 'samples/economy'; os.makedirs(OUT, exist_ok=True)
def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; the-margin research; +https://ka82205.github.io/the-margin/)', 'Accept': '*/*'})
            with urllib.request.urlopen(req, timeout=60) as r: return r.read()
        except Exception as e:
            print('retry', url, e); time.sleep(3 * (i + 1))
    raise RuntimeError(url)
open(f'{OUT}/medianLevel.xlsx', 'wb').write(get('https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/survey-of-professional-forecasters/historical-data/medianLevel.xlsx'))
for sid, start in (('CPIAUCSL', '1947-01-01'), ('B230RC0Q173SBEA', '1947-01-01'), ('GDPC1', '1947-01-01')):
    open(f'{OUT}/{sid}.csv', 'wb').write(get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}'))
print(sorted(os.listdir(OUT)))
