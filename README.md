# Dubai Rental Yield Calculator

A command-line tool that calculates gross and net rental yields for Dubai
property using live listing data from the
[Bayut API](https://rapidapi.com/happyendpoint/api/uae-real-estate3/).

Compare yields across areas, break an area down by bedroom count, adjust the
holding-cost assumptions, and export to CSV.

Built by [Happy Endpoint](https://happyendpoint.com).

---

## Why rental yield matters

Rental yield is the headline metric for buy-to-let investors in Dubai. It tells
you what annual return to expect from rent relative to purchase price.

Dubai is one of the highest-yielding major property markets in the world.
Studios and one-bedroom apartments in areas like JVC regularly show 7-8% gross,
against roughly 3-4% in London, 3-5% in New York, and 2-3% in Singapore.

But yields vary a lot by area, unit size, and bedroom count, and the headline
gross figure hides real costs. This tool computes both, from live market data.

---

## How yield is calculated

### Gross rental yield

```
Gross Yield (%) = (Annual Rent / Purchase Price) x 100
```

Simple, and what most listings quote. It ignores every cost of ownership.

### Net rental yield

```
Net Yield (%) = ((Annual Rent - Annual Costs) / Purchase Price) x 100
```

Typical annual costs in Dubai, all adjustable at the command line:

| Cost | Default | Flag |
|---|---|---|
| Service charges | AED 129 per sqm per year, about AED 12 per sqft | `--service-charge` |
| Property management | 7% of annual rent | `--management-pct` |
| Maintenance reserve | 1% of property value | `--maintenance-pct` |
| Vacancy allowance | 7.5% of annual rent | `--vacancy-pct` |

Utilities are normally paid by the tenant in Dubai, so they are not deducted.

The gap between gross and net is larger than most people expect. A 6% gross yield
in Dubai Marina lands closer to 3.5% net.

---

## Install

```bash
git clone https://github.com/happyendpointhq/dubai-rental-yield-calculator
cd dubai-rental-yield-calculator
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Add your API key:

```bash
cp .env.example .env
# then edit .env
```

Get a key, free tier available, at
https://rapidapi.com/happyendpoint/api/uae-real-estate3/

---

## Usage

### Compare areas

```bash
python yield_calc.py --compare
```

```
Dubai rental yield comparison, 1 Bedroom apartments
==========================================================================
Area                       Median sale     Median rent    Gross      Net
--------------------------------------------------------------------------
JVC                            890,000          70,000    7.87%    4.65%
JLT                          1,599,990          80,000    5.00%    2.62%
Business Bay                 1,650,000         100,000    6.06%    3.69%
Dubai Marina                 1,500,000          90,000    6.00%    3.49%
Downtown Dubai               2,100,000         115,000    5.48%    3.20%
Dubai Hills Estate           1,650,000          90,000    5.45%    3.12%
Palm Jumeirah                3,700,000         140,000    3.78%    1.86%
```

### A single area

```bash
python yield_calc.py --area "dubai marina" --rooms 1
```

```
Dubai Marina - 1 Bedroom apartments
-----------------------------------
Sample size (sale):   25 listings
Sample size (rent):   25 listings
Median sale price:    AED 1,500,000
Median annual rent:   AED 90,000
Median size:          74 sqm (801 sqft)
Gross rental yield:   6.00%

Net yield estimate, using typical holding costs:
  Service charges:    AED      9,600/year
  Management fee:     AED      6,300/year (7.0% of rent)
  Maintenance:        AED     15,000/year (1.0% of value)
  Vacancy allowance:  AED      6,750/year (7.5% of rent)
  Total costs:        AED     37,650/year
  Net rental yield:   3.49%
```

Any area name works, not just the presets. Unknown names are resolved through
the API's autocomplete endpoint.

### Break an area down by bedroom count

```bash
python yield_calc.py --area jvc --all-rooms
```

```
JVC - yield by bedroom count
==================================================================
Type               Median sale     Median rent    Gross      Net
------------------------------------------------------------------
Studio                 700,000          45,000    6.43%    3.80%
1 Bedroom              890,000          70,000    7.87%    4.65%
2 Bedroom            1,711,600          85,000    4.97%    2.34%
3 Bedroom            2,279,050         149,999    6.58%    3.86%
```

### Adjust cost assumptions

Service charges vary a lot by building. If you know the real figure, use it:

```bash
python yield_calc.py --area "downtown dubai" --service-charge 215 --vacancy-pct 5
```

### Export to CSV

```bash
python yield_calc.py --compare --export yields.csv
```

---

## Method notes

**Medians, not means.** Property listings have long upper tails. A single
penthouse drags a mean well away from anything a normal buyer would see.

**Asking prices, not transactions.** This reads listings, so it measures what
sellers and landlords are asking. Actual sale prices run lower. For completed
transaction data use the `/transactions` endpoint, covered in
[bayut-api-python-examples](https://github.com/happyendpointhq/bayut-api-python-examples).

**Sample sizes are one page of results per query**, around 25 listings each side.
Enough to be indicative, not enough to be a valuation.

**Location IDs are verified.** A wrong location ID returns a different area
rather than an error, so the preset IDs in `yield_calc.py` were each confirmed
through `/autocomplete`. If you add your own, confirm them the same way.

---

## Preset areas

| Area | Location ID |
|---|---|
| JVC | 5416 |
| JLT | 5152 |
| Business Bay | 5093 |
| Dubai Marina | 5003 |
| Downtown Dubai | 6901 |
| Dubai Hills Estate | 8288 |
| Palm Jumeirah | 5460 |

---

## FAQ

### Why is my net yield so much lower than the gross figure agents quote?

Because agents quote gross. Service charges alone remove a meaningful chunk in
Dubai, and maintenance plus vacancy allowance take more. The defaults here are
deliberately realistic rather than flattering.

### Are these real transaction prices?

No, they are asking prices from live listings. See the method notes.

### Can I use this for areas outside Dubai?

Yes. Any UAE area the API knows resolves through autocomplete, including Abu
Dhabi and Sharjah communities.

### Do I need a paid RapidAPI plan?

No. The free tier covers normal use. A full `--compare` run makes 14 requests.

### Where does the service charge default come from?

AED 129 per sqm per year, roughly AED 12 per sqft, which sits mid-range for
Dubai apartment buildings. Towers with extensive facilities run considerably
higher. Use `--service-charge` with the real figure when you have it.

---

## Related repos

- [bayut-api](https://github.com/happyendpointhq/bayut-api) - the API this is built on
- [bayut-api-python-examples](https://github.com/happyendpointhq/bayut-api-python-examples) - client and nine runnable examples
- [dubai-property-price-tracker](https://github.com/happyendpointhq/dubai-property-price-tracker) - monitors listings and alerts on price drops
- [uae-real-estate-data-guide](https://github.com/happyendpointhq/uae-real-estate-data-guide) - every route to UAE property data
- [propertyfinder-api](https://github.com/happyendpointhq/propertyfinder-api) - the other major UAE portal

---

## Disclaimer

Happy Endpoint is an independent provider. This project is **not affiliated
with, endorsed by, sponsored by, or connected to** any of the websites,
platforms, retailers, or marketplaces referenced here or reachable through the
underlying APIs.

All product names, brands, trademarks, and registered trademarks are the
property of their respective owners. Any reference to them is descriptive only,
to identify the subject matter of the data, and does not imply any association
or endorsement.

Users are responsible for ensuring their use of any data complies with
applicable laws and the terms of service of the relevant source.

---

## About Happy Endpoint

[Happy Endpoint](https://happyendpoint.com) builds and maintains real-time data
APIs for property portals, retailers, and marketplaces. All APIs are available on
RapidAPI with a free tier.

- Catalogue: [happyendpoint.com/library](https://happyendpoint.com/library)
- Datasets: [happyendpoint.com/datasets](https://happyendpoint.com/datasets)
- Documentation: [docs.happyendpoint.com](https://docs.happyendpoint.com)
- Contact: happyendpointhq@gmail.com

Need bulk Bayut data, 100K+ records? Email happyendpointhq@gmail.com

## Licence

MIT. See [LICENSE](LICENSE).
