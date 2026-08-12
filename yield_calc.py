#!/usr/bin/env python3
"""
Dubai rental yield calculator.

Pulls live asking prices from the Bayut API and computes gross and net rental
yields by area, property type, and bedroom count.

    python yield_calc.py --compare
    python yield_calc.py --area "dubai marina" --rooms 1
    python yield_calc.py --area jvc --all-rooms
    python yield_calc.py --compare --export yields.csv

Yields are calculated from asking prices, not completed transactions. Treat them
as a screening tool for where to look, not as a valuation.
"""

import argparse
import csv
import os
import statistics
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

HOST = "uae-real-estate3.p.rapidapi.com"
BASE_URL = f"https://{HOST}"

# Location IDs verified against /autocomplete. A wrong ID returns a different
# area rather than an error, so these are checked rather than assumed.
AREAS = {
    "JVC": "5416",
    "JLT": "5152",
    "Business Bay": "5093",
    "Dubai Marina": "5003",
    "Downtown Dubai": "6901",
    "Dubai Hills Estate": "8288",
    "Palm Jumeirah": "5460",
}

# Bedroom filter values accepted by the API. "0" is a studio.
ROOM_TYPES = [("Studio", "0"), ("1 Bedroom", "1"), ("2 Bedroom", "2"), ("3 Bedroom", "3")]

# Typical Dubai holding costs. Override at the command line.
DEFAULTS = {
    "service_charge_per_sqm": 129.0,  # roughly AED 12 per sqft
    "management_pct": 7.0,            # percent of annual rent
    "maintenance_pct": 1.0,           # percent of property value
    "vacancy_pct": 7.5,               # percent of annual rent
}

SQM_TO_SQFT = 10.7639


class ApiError(Exception):
    pass


def api_key():
    key = os.getenv("RAPIDAPI_KEY")
    if not key:
        raise ApiError(
            "No RAPIDAPI_KEY found. Put it in a .env file or export it.\n"
            "Get a key at https://rapidapi.com/happyendpoint/api/uae-real-estate3/"
        )
    return key


def get(path, **params):
    params = {k: v for k, v in params.items() if v is not None}
    headers = {"x-rapidapi-host": HOST, "x-rapidapi-key": api_key()}

    for attempt in range(3):
        r = requests.get(f"{BASE_URL}{path}", params=params, headers=headers, timeout=30)
        if r.status_code == 429:
            time.sleep(2**attempt)
            continue
        if r.status_code in (401, 403):
            raise ApiError(
                f"{r.status_code} from the API. Check your key and that your "
                "RapidAPI plan covers this endpoint."
            )
        r.raise_for_status()
        return r.json().get("data", {})

    raise ApiError(f"Rate limited after 3 attempts on {path}")


def resolve_area(name):
    """Turn an area name into a location ID, preferring the busiest match."""
    for known, location_id in AREAS.items():
        if known.lower() == name.lower():
            return known, location_id

    locations = get("/autocomplete", query=name, langs="en").get("locations", [])
    if not locations:
        raise ApiError(f"No location matched '{name}'")

    best = max(locations, key=lambda loc: loc.get("adCount", 0) or 0)
    return best.get("name", {}).get("en", name), best.get("externalID")


def collect(location_id, purpose, rooms, property_type="apartments"):
    data = get(
        "/search-property",
        purpose=purpose,
        location_ids=location_id,
        property_type=property_type,
        rooms=rooms,
        langs="en",
    )
    props = data.get("properties", [])
    prices = [p["price"] for p in props if p.get("price")]
    areas = [p["area"] for p in props if p.get("area")]
    return prices, areas


def yield_for(location_id, rooms, property_type="apartments"):
    """Median asking sale price against median annual asking rent."""
    sale_prices, sale_areas = collect(location_id, "for-sale", rooms, property_type)
    rent_prices, _ = collect(location_id, "for-rent", rooms, property_type)

    if not sale_prices or not rent_prices:
        return None

    # Median rather than mean. Listing prices have long upper tails that pull a
    # mean well away from anything a buyer would actually see.
    median_sale = statistics.median(sale_prices)
    median_rent = statistics.median(rent_prices)
    median_area = statistics.median(sale_areas) if sale_areas else 0

    return {
        "median_sale": median_sale,
        "median_rent": median_rent,
        "median_area_sqm": median_area,
        "gross_yield": (median_rent / median_sale) * 100,
        "sample_sale": len(sale_prices),
        "sample_rent": len(rent_prices),
    }


def net_yield(result, costs):
    """Subtract typical holding costs from gross rent."""
    sale = result["median_sale"]
    rent = result["median_rent"]
    area_sqm = result["median_area_sqm"]

    service = area_sqm * costs["service_charge_per_sqm"]
    management = rent * costs["management_pct"] / 100
    maintenance = sale * costs["maintenance_pct"] / 100
    vacancy = rent * costs["vacancy_pct"] / 100
    total = service + management + maintenance + vacancy

    return {
        "service_charges": service,
        "management_fee": management,
        "maintenance": maintenance,
        "vacancy_allowance": vacancy,
        "total_costs": total,
        "net_yield": ((rent - total) / sale) * 100,
    }


def cmd_compare(args, costs):
    rooms = str(args.rooms)
    label = dict(ROOM_TYPES).get(rooms, f"{rooms} Bedroom")

    print(f"Dubai rental yield comparison, {label} apartments")
    print("=" * 74)
    print(f"{'Area':<22}{'Median sale':>16}{'Median rent':>16}{'Gross':>9}{'Net':>9}")
    print("-" * 74)

    rows = []
    for area, location_id in AREAS.items():
        result = yield_for(location_id, rooms)
        if not result:
            print(f"{area:<22}{'no data':>16}")
            continue
        net = net_yield(result, costs)
        print(
            f"{area:<22}{result['median_sale']:>16,.0f}{result['median_rent']:>16,.0f}"
            f"{result['gross_yield']:>8.2f}%{net['net_yield']:>8.2f}%"
        )
        rows.append(
            {
                "area": area,
                "bedrooms": label,
                "median_sale_aed": round(result["median_sale"]),
                "median_annual_rent_aed": round(result["median_rent"]),
                "gross_yield_pct": round(result["gross_yield"], 2),
                "net_yield_pct": round(net["net_yield"], 2),
                "sample_size": result["sample_sale"] + result["sample_rent"],
            }
        )

    print("\nAsking prices, not transactions. Net yield uses default cost assumptions.")
    return rows


def cmd_area(args, costs):
    name, location_id = resolve_area(args.area)
    rooms = str(args.rooms)
    label = dict(ROOM_TYPES).get(rooms, f"{rooms} Bedroom")

    result = yield_for(location_id, rooms)
    if not result:
        print(f"No data for {name} with {label}")
        return []

    net = net_yield(result, costs)

    print(f"{name} - {label} apartments")
    print("-" * (len(name) + len(label) + 14))
    print(f"Sample size (sale):   {result['sample_sale']} listings")
    print(f"Sample size (rent):   {result['sample_rent']} listings")
    print(f"Median sale price:    AED {result['median_sale']:,.0f}")
    print(f"Median annual rent:   AED {result['median_rent']:,.0f}")
    print(f"Median size:          {result['median_area_sqm']:.0f} sqm "
          f"({result['median_area_sqm'] * SQM_TO_SQFT:.0f} sqft)")
    print(f"Gross rental yield:   {result['gross_yield']:.2f}%")
    print()
    print("Net yield estimate, using typical holding costs:")
    print(f"  Service charges:    AED {net['service_charges']:>10,.0f}/year")
    print(f"  Management fee:     AED {net['management_fee']:>10,.0f}/year "
          f"({costs['management_pct']}% of rent)")
    print(f"  Maintenance:        AED {net['maintenance']:>10,.0f}/year "
          f"({costs['maintenance_pct']}% of value)")
    print(f"  Vacancy allowance:  AED {net['vacancy_allowance']:>10,.0f}/year "
          f"({costs['vacancy_pct']}% of rent)")
    print(f"  Total costs:        AED {net['total_costs']:>10,.0f}/year")
    print(f"  Net rental yield:   {net['net_yield']:.2f}%")

    return [
        {
            "area": name,
            "bedrooms": label,
            "median_sale_aed": round(result["median_sale"]),
            "median_annual_rent_aed": round(result["median_rent"]),
            "gross_yield_pct": round(result["gross_yield"], 2),
            "net_yield_pct": round(net["net_yield"], 2),
            "sample_size": result["sample_sale"] + result["sample_rent"],
        }
    ]


def cmd_all_rooms(args, costs):
    name, location_id = resolve_area(args.area)

    print(f"{name} - yield by bedroom count")
    print("=" * 66)
    print(f"{'Type':<14}{'Median sale':>16}{'Median rent':>16}{'Gross':>9}{'Net':>9}")
    print("-" * 66)

    rows = []
    for label, rooms in ROOM_TYPES:
        result = yield_for(location_id, rooms)
        if not result:
            print(f"{label:<14}{'no data':>16}")
            continue
        net = net_yield(result, costs)
        print(
            f"{label:<14}{result['median_sale']:>16,.0f}{result['median_rent']:>16,.0f}"
            f"{result['gross_yield']:>8.2f}%{net['net_yield']:>8.2f}%"
        )
        rows.append(
            {
                "area": name,
                "bedrooms": label,
                "median_sale_aed": round(result["median_sale"]),
                "median_annual_rent_aed": round(result["median_rent"]),
                "gross_yield_pct": round(result["gross_yield"], 2),
                "net_yield_pct": round(net["net_yield"], 2),
                "sample_size": result["sample_sale"] + result["sample_rent"],
            }
        )

    print("\nSmaller units usually yield more. They also turn over more often.")
    return rows


def export_csv(rows, filename):
    if not rows:
        print("Nothing to export")
        return
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nExported {len(rows)} rows to {filename}")


def main():
    p = argparse.ArgumentParser(
        description="Calculate Dubai rental yields from live Bayut listing data.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--compare", action="store_true", help="compare the main investment areas")
    p.add_argument("--area", help="a single area, by name")
    p.add_argument("--all-rooms", action="store_true", help="break an area down by bedroom count")
    p.add_argument("--rooms", default="1", help="bedroom count, 0 for studio (default: 1)")
    p.add_argument("--export", metavar="FILE", help="write results to CSV")

    p.add_argument("--service-charge", type=float, default=DEFAULTS["service_charge_per_sqm"],
                   help="service charge in AED per sqm per year")
    p.add_argument("--management-pct", type=float, default=DEFAULTS["management_pct"],
                   help="management fee as a percent of annual rent")
    p.add_argument("--maintenance-pct", type=float, default=DEFAULTS["maintenance_pct"],
                   help="maintenance reserve as a percent of property value")
    p.add_argument("--vacancy-pct", type=float, default=DEFAULTS["vacancy_pct"],
                   help="vacancy allowance as a percent of annual rent")

    args = p.parse_args()

    costs = {
        "service_charge_per_sqm": args.service_charge,
        "management_pct": args.management_pct,
        "maintenance_pct": args.maintenance_pct,
        "vacancy_pct": args.vacancy_pct,
    }

    try:
        if args.all_rooms:
            if not args.area:
                p.error("--all-rooms needs --area")
            rows = cmd_all_rooms(args, costs)
        elif args.area:
            rows = cmd_area(args, costs)
        elif args.compare:
            rows = cmd_compare(args, costs)
        else:
            p.print_help()
            return 0

        if args.export:
            export_csv(rows, args.export)
    except ApiError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
