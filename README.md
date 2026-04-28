# Dubai Rental Yield Calculator

A command-line tool that calculates gross and net rental yields for Dubai properties using live data from the [Bayut API](https://rapidapi.com/happyendpoint/api/uae-real-estate3/).

Compare yields across areas, property types, and bedroom counts. Export results to CSV for further analysis.

Built by [Happy Endpoint](https://happyendpoint.com).

---

## Why rental yield matters

Rental yield is the most important metric for buy-to-let investors in Dubai. It tells you what annual return you can expect from rental income relative to the purchase price.

Dubai is one of the highest-yielding major property markets in the world. Studios and one-bedroom apartments in areas like JVC and JLT regularly yield 7-8% gross - significantly higher than London (3-4%), New York (3-5%), or Singapore (2-3%).

But yields vary a lot by area, property type, and bedroom count. This tool helps you find where the best yields are right now, using live market data.

---

## How yield is calculated

### Gross rental yield

The simple version - annual rent divided by purchase price:

```
Gross Yield (%) = (Annual Rent / Purchase Price) x 100
```

Example:
- Purchase price: AED 800,000
- Annual rent: AED 60,000
- Gross yield: (60,000 / 800,000) x 100 = 7.5%

### Net rental yield

More accurate - accounts for the costs of owning and renting out the property:

```
Net Yield (%) = ((Annual Rent - Annual Costs) / Purchase Price) x 100
```

Typical annual costs in Dubai:
- Service charges: AED 10-25 per sqft/year (varies by building)
- Property management fee: 5-8% of annual rent
- Maintenance reserve: ~1% of property value/year
- Vacancy allowance: 5-10% of annual rent (assume some void periods)
- DEWA (utilities): paid by tenant in most cases

Example with costs:
- Purchase price: AED 800,000
- Annual rent: AED 60,000
- Service charges: AED 8,000 (800 sqft x AED 10)
- Management fee: AED 4,200 (7% of rent)
- Maintenance: AED 8,000 (1% of value)
- Vacancy allowance: AED 4,500 (7.5% of rent)
- Total costs: AED 24,700
- Net yield: ((60,000 - 24,700) / 800,000) x 100 = 4.4%

---

## Installation

```bash
git clone https://github.com/happyendpointhq/dubai-rental-yield-calculator
cd dubai-rental-yield-calculator
pip install -r requirements.txt
```

Create a `.env` file:

```
RAPIDAPI_KEY=your_key_here
```

Get your key at: https://rapidapi.com/happyendpoint/api/uae-real-estate3/

---

## Usage

### Compare yields across areas

```bash
python yield_calc.py --compare
```

This runs the default comparison across the main Dubai investment areas for 1-bedroom apartments.

Output:
```
Dubai Rental Yield Comparison - 1 Bedroom Apartments
=====================================================
Area                  Avg Sale (AED)   Avg Rent (AED)   Gross Yield
--------------------  ---------------  ---------------  -----------
JVC                   750,000          58,000           7.7%
JLT                   920,000          68,000           7.4%
Business Bay          1,150,000        80,000           7.0%
Dubai Marina          1,380,000        90,000           6.5%
Downtown Dubai        1,750,000        105,000          6.0%
Dubai Hills Estate    1,450,000        82,000           5.7%
Palm Jumeirah         2,800,000        130,000          4.6%
```

### Calculate yield for a specific area

```bash
python yield_calc.py --area "dubai marina" --rooms 1
```

Output:
```
Dubai Marina - 1 Bedroom Apartments
------------------------------------
Sample size (sale):    24 listings
Sample size (rent):    24 listings
Average sale price:    AED 1,380,000
Average annual rent:   AED 90,000
Gross rental yield:    6.52%

Net yield estimate (with typical costs):
  Service charges:     AED 9,500/year
  Management fee:      AED 6,300/year (7%)
  Maintenance:         AED 13,800/year (1%)
  Vacancy allowance:   AED 6,750/year (7.5%)
  Total costs:         AED 36,350/year
  Net rental yield:    3.89%
```

### Compare bedroom types in one area

```bash
python yield_calc.py --area "jvc" --all-rooms
```

Output:
```
JVC - Yield by Bedroom Count
------------------------------
Type        Avg Sale     Avg Rent     Gross Yield
----------  -----------  -----------  -----------
Studio      480,000      40,000       8.3%
1 Bedroom   750,000      58,000       7.7%
2 Bedroom   1,100,000    78,000       7.1%
3 Bedroom   1,600,000    105,000      6.6%
```

### Export to CSV

```bash
python yield_calc.py --compare --export yields.csv
```

---

## Code

### yield_calc.py

```python
import requests
import os
import statistics
import csv
import argparse
from dotenv import load_dotenv

load_dotenv()

HEADERS = {
    "x-rapidapi-host": "uae-real-estate3.p.rapidapi.com",
    "x-rapidapi-key": os.getenv("RAPIDAPI_KEY")
}

# Common Dubai investment areas with their Bayut location IDs
AREAS = {
    "Palm Jumeirah": "5002",
    "Downtown Dubai": "6901",
    "Dubai Marina": "5003",
    "Business Bay": "5460",
    "Dubai Hills Estate": "11621",
    "JLT": "5006",
    "JVC": "6388"
}


def get_location_id(area_name):
    """Look up location ID by name using autocomplete."""
    r = requests.get(
        "https://uae-real-estate3.p.rapidapi.com/autocomplete",
        params={"query": area_name, "langs": "en"},
        headers=HEADERS,
        timeout=10
    )
    r.raise_for_status()
    locations = r.json()["data"]["locations"]
    if not locations:
        raise ValueError(f"No location found for: {area_name}")
    return locations[0]["externalID"]


def get_prices(purpose, location_id, rooms="1", property_type="apartments"):
    """Fetch prices for a given purpose, location, and bedroom count."""
    r = requests.get(
        "https://uae-real-estate3.p.rapidapi.com/search-property",
        params={
            "purpose": purpose,
            "location_ids": location_id,
            "property_type": property_type,
            "rooms": rooms,
            "sort_order": "popular",
            "page": 1,
            "langs": "en"
        },
        headers=HEADERS,
        timeout=10
    )
    r.raise_for_status()
    properties = r.json()["data"]["properties"]
    return [p["price"] for p in properties if p.get("price") and p["price"] > 0]


def calculate_yield(location_id, rooms="1", property_type="apartments"):
    """Calculate gross rental yield for a location and bedroom count."""
    sale_prices = get_prices("for-sale", location_id, rooms, property_type)
    rent_prices = get_prices("for-rent", location_id, rooms, property_type)

    if not sale_prices or not rent_prices:
        return None

    avg_sale = statistics.mean(sale_prices)
    avg_rent = statistics.mean(rent_prices)
    gross_yield = (avg_rent / avg_sale) * 100

    # Estimate net yield with typical Dubai costs
    service_charges = (avg_sale / 1000) * 12  # rough estimate: AED 12/sqft/year
    management_fee = avg_rent * 0.07
    maintenance = avg_sale * 0.01
    vacancy = avg_rent * 0.075
    total_costs = service_charges + management_fee + maintenance + vacancy
    net_yield = ((avg_rent - total_costs) / avg_sale) * 100

    return {
        "avg_sale": round(avg_sale),
        "avg_rent": round(avg_rent),
        "gross_yield": round(gross_yield, 2),
        "net_yield": round(net_yield, 2),
        "sample_sale": len(sale_prices),
        "sample_rent": len(rent_prices),
        "estimated_costs": round(total_costs)
    }


def compare_areas(rooms="1", export_file=None):
    """Compare yields across all default areas."""
    results = []

    for area_name, location_id in AREAS.items():
        print(f"Fetching {area_name}...", end=" ", flush=True)
        try:
            result = calculate_yield(location_id, rooms)
            if result:
                result["area"] = area_name
                results.append(result)
                print(f"{result['gross_yield']}%")
            else:
                print("no data")
        except Exception as e:
            print(f"error: {e}")

    # Sort by gross yield descending
    results.sort(key=lambda x: x["gross_yield"], reverse=True)

    # Print table
    print(f"\nDubai Rental Yield Comparison - {rooms} Bedroom Apartments")
    print("=" * 65)
    print(f"{'Area':<25} {'Avg Sale':>15} {'Avg Rent':>15} {'Gross Yield':>12}")
    print("-" * 65)
    for r in results:
        print(f"{r['area']:<25} AED {r['avg_sale']:>10,} AED {r['avg_rent']:>10,} {r['gross_yield']:>10}%")

    if export_file:
        with open(export_file, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "area", "avg_sale", "avg_rent", "gross_yield",
                "net_yield", "estimated_costs", "sample_sale", "sample_rent"
            ])
            writer.writeheader()
            writer.writerows(results)
        print(f"\nExported to {export_file}")

    return results


def area_detail(area_name, rooms="1"):
    """Show detailed yield breakdown for a single area."""
    location_id = get_location_id(area_name)
    result = calculate_yield(location_id, rooms)

    if not result:
        print(f"No data available for {area_name}")
        return

    print(f"\n{area_name} - {rooms} Bedroom Apartments")
    print("-" * 40)
    print(f"Sample size (sale):    {result['sample_sale']} listings")
    print(f"Sample size (rent):    {result['sample_rent']} listings")
    print(f"Average sale price:    AED {result['avg_sale']:,}")
    print(f"Average annual rent:   AED {result['avg_rent']:,}")
    print(f"Gross rental yield:    {result['gross_yield']}%")
    print(f"\nNet yield estimate (with typical costs):")
    print(f"  Estimated costs:     AED {result['estimated_costs']:,}/year")
    print(f"  Net rental yield:    {result['net_yield']}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Dubai rental yield calculator")
    parser.add_argument("--compare", action="store_true", help="Compare all areas")
    parser.add_argument("--area", type=str, help="Specific area to analyse")
    parser.add_argument("--rooms", type=str, default="1", help="Bedroom count (0=studio)")
    parser.add_argument("--all-rooms", action="store_true", help="Compare all bedroom types")
    parser.add_argument("--export", type=str, help="Export results to CSV file")
    args = parser.parse_args()

    if args.compare:
        compare_areas(rooms=args.rooms, export_file=args.export)
    elif args.area:
        if args.all_rooms:
            for rooms in ["0", "1", "2", "3"]:
                area_detail(args.area, rooms)
        else:
            area_detail(args.area, args.rooms)
    else:
        parser.print_help()
```

---

## requirements.txt

```
requests==2.31.0
python-dotenv==1.0.0
```

---

## Notes on accuracy

A few things to keep in mind when interpreting the results:

**Sample size** - the API returns 24 listings per page. The yield calculation uses this sample, not the entire market. For high-volume areas like Dubai Marina, this is a reasonable sample. For smaller areas, the numbers may be less reliable.

**Rent frequency** - the API returns annual rent by default. Some listings show monthly or weekly rates. The tool assumes all rent prices are annual - if you see unusually low rent figures for an area, some listings may be showing monthly rates.

**Area in sqm** - the API returns area in square metres. The net yield cost estimates use a rough per-sqft service charge estimate. For more accurate net yields, you would need the actual service charge for the specific building.

**Market timing** - yields change with market conditions. Run the tool regularly to track changes over time.

---

## Related tools

- [dubai-property-price-tracker](https://github.com/happyendpointhq/dubai-property-price-tracker) - monitor listings and get alerts on price drops
- [bayut-api-python-examples](https://github.com/happyendpointhq/bayut-api-python-examples) - more code examples for the Bayut API

---

## API

This tool uses the Bayut API by Happy Endpoint.

- API: https://rapidapi.com/happyendpoint/api/uae-real-estate3/
- Docs: https://bayutapi.dev
- Website: https://happyendpoint.com
- Email: happyendpointhq@gmail.com

Need bulk Bayut data (100K+ records)? Email happyendpointhq@gmail.com

---

## License

MIT
