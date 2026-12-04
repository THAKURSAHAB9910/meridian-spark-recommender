"""
Generate realistic, domain-authentic e-commerce datasets for Meridian Goods.

Produces raw messy CSVs in data/raw/ so that the PySpark ingestion & cleaning
pipeline (Task 2) performs genuine deduplication, schema normalization,
return/outlier filtering, and missing-value handling.
"""

from __future__ import annotations

import csv
import os
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42

PRODUCTS = [
    # Coffee & Kitchen
    ("P101", "Precision Pour-Over Kettle", "Coffee & Kitchen", 88.00, 4.8, "kettle,pour-over,morning"),
    ("P102", "Conical Burr Hand Grinder", "Coffee & Kitchen", 115.00, 4.9, "grinder,espresso,coffee"),
    ("P103", "Ceramic V60 Dripper", "Coffee & Kitchen", 28.00, 4.7, "dripper,filter,coffee"),
    ("P104", "Double-Wall Espresso Glasses", "Coffee & Kitchen", 34.00, 4.6, "glassware,espresso,kitchen"),
    ("P105", "Digital Brew Scale (0.1g)", "Coffee & Kitchen", 46.00, 4.8, "scale,timer,coffee"),
    ("P106", "Single-Origin Ethiopian Beans", "Coffee & Kitchen", 22.00, 4.9, "beans,roast,coffee"),
    ("P107", "Artisan Matcha Whisk Set", "Coffee & Kitchen", 42.00, 4.7, "matcha,tea,ceramic"),
    ("P108", "Seasoned Cast Iron Skillet", "Coffee & Kitchen", 64.00, 4.8, "cookware,kitchen,skillet"),
    # Workspace & Desk
    ("P201", "Solid Walnut Monitor Riser", "Workspace & Desk", 129.00, 4.8, "desk,walnut,ergonomic"),
    ("P202", "Tactile Mechanical Keyboard", "Workspace & Desk", 148.00, 4.9, "keyboard,typing,desk"),
    ("P203", "Warm LED Architect Lamp", "Workspace & Desk", 76.00, 4.7, "lighting,desk,lamp"),
    ("P204", "Merino Felt Desk Mat", "Workspace & Desk", 39.00, 4.6, "felt,desk,mat"),
    ("P205", "Ergonomic Vertical Mouse", "Workspace & Desk", 68.00, 4.5, "mouse,ergonomic,workspace"),
    ("P206", "Machined Brass Fountain Pen", "Workspace & Desk", 54.00, 4.8, "pen,writing,brass"),
    ("P207", "Lay-Flat Dotted Notebook", "Workspace & Desk", 21.00, 4.7, "notebook,journal,paper"),
    ("P208", "100W GaN USB-C Dock", "Workspace & Desk", 79.00, 4.7, "usb-c,charger,desk"),
    # Trail & Wellness
    ("P301", "Insulated Trail Flask 32oz", "Trail & Wellness", 38.00, 4.8, "hydration,flask,trail"),
    ("P302", "Merino Crew Trail Socks", "Trail & Wellness", 24.00, 4.9, "socks,merino,hiking"),
    ("P303", "Cork Alignment Yoga Mat", "Trail & Wellness", 84.00, 4.7, "yoga,cork,wellness"),
    ("P304", "Packable Ripstop Windbreaker", "Trail & Wellness", 118.00, 4.6, "jacket,outdoor,trail"),
    ("P305", "Polarized Trail Sunglasses", "Trail & Wellness", 95.00, 4.7, "eyewear,sun,outdoor"),
    ("P306", "Deep-Tissue Foam Roller", "Trail & Wellness", 36.00, 4.6, "recovery,fitness,wellness"),
    ("P307", "Lightweight Hydration Vest", "Trail & Wellness", 112.00, 4.8, "running,trail,vest"),
    ("P308", "Canvas Weekender Duffel", "Trail & Wellness", 134.00, 4.7, "duffel,weekend,bag"),
    # Audio & Focus
    ("P401", "Studio Reference Headphones", "Audio & Focus", 225.00, 4.9, "headphones,audio,focus"),
    ("P402", "Walnut Bluetooth Speaker", "Audio & Focus", 159.00, 4.8, "speaker,walnut,audio"),
    ("P403", "Acoustic Focus Earplugs", "Audio & Focus", 29.00, 4.6, "earplugs,sleep,focus"),
    ("P404", "Braided Studio Patch Cable", "Audio & Focus", 19.00, 4.5, "cable,audio,accessories"),
    ("P405", "Portable Hi-Fi DAC Dongle", "Audio & Focus", 62.00, 4.7, "dac,hi-fi,audio"),
    ("P406", "Acoustic Desk Felt Panels", "Audio & Focus", 58.00, 4.5, "acoustic,studio,focus"),
    # Home & Living
    ("P501", "Belgian Linen Throw Blanket", "Home & Living", 92.00, 4.8, "linen,throw,living"),
    ("P502", "Cedar & Vetiver Soy Candle", "Home & Living", 28.00, 4.8, "candle,scent,home"),
    ("P503", "Stoneware Bedside Carafe", "Home & Living", 44.00, 4.7, "carafe,ceramic,home"),
    ("P504", "Woven Seagrass Basket", "Home & Living", 48.00, 4.6, "storage,woven,home"),
    ("P505", "Amber Glass Dispenser Set", "Home & Living", 32.00, 4.7, "bath,glass,home"),
    ("P506", "Minimalist Matte Wall Clock", "Home & Living", 66.00, 4.6, "clock,decor,living"),
    # Travel & Carry
    ("P601", "Waxed Canvas Tech Pouch", "Travel & Carry", 45.00, 4.8, "pouch,organizer,carry"),
    ("P602", "24L Everyday Commuter Pack", "Travel & Carry", 168.00, 4.9, "backpack,commute,travel"),
    ("P603", "Full-Grain Leather Cardholder", "Travel & Carry", 52.00, 4.7, "wallet,leather,carry"),
    ("P604", "Leather Passport Sleeve", "Travel & Carry", 59.00, 4.8, "passport,travel,leather"),
    ("P605", "Compression Packing Cubes", "Travel & Carry", 41.00, 4.7, "packing,luggage,travel"),
    ("P606", "Recycled Carry-On Spinner", "Travel & Carry", 245.00, 4.8, "luggage,carry-on,travel"),
]

FIRST_NAMES = [
    "Aarav", "Priya", "Rohan", "Ananya", "Kabir", "Meera", "Vikram", "Ishita",
    "Nikhil", "Sanya", "Dev", "Tara", "Arjun", "Neha", "Siddharth", "Kavya",
    "Maya", "Liam", "Elena", "Noah", "Clara", "Ethan", "Nora", "Julian",
    "Zara", "Owen", "Hannah", "Lucas", "Aria", "Daniel", "Rhea", "Karan",
]

LAST_NAMES = [
    "Mehta", "Nair", "Sharma", "Kapoor", "Verma", "Iyer", "Patel", "Rao",
    "Joshi", "Malhotra", "Kulkarni", "Bhat", "Desai", "Sinha", "Gupta", "Sen",
    "Brooks", "Hayes", "Bennett", "Reed", "Foster", "Cole", "Ward", "Price",
]

CITIES = [
    "Bengaluru", "Mumbai", "Pune", "Delhi NCR", "Hyderabad",
    "Austin", "Seattle", "Brooklyn", "Portland", "Chicago",
]

PERSONAS = {
    "Morning Ritualist": {
        "primary": ["Coffee & Kitchen", "Home & Living"],
        "secondary": ["Workspace & Desk"],
        "anchor_bundles": [
            ["P101", "P103", "P105", "P106"],
            ["P102", "P104", "P106"],
            ["P107", "P502", "P503"],
        ],
    },
    "Remote Builder": {
        "primary": ["Workspace & Desk", "Audio & Focus"],
        "secondary": ["Coffee & Kitchen", "Travel & Carry"],
        "anchor_bundles": [
            ["P201", "P202", "P204", "P208"],
            ["P203", "P206", "P207"],
            ["P401", "P405", "P205"],
        ],
    },
    "Weekend Hiker": {
        "primary": ["Trail & Wellness"],
        "secondary": ["Travel & Carry", "Coffee & Kitchen"],
        "anchor_bundles": [
            ["P301", "P302", "P304", "P305"],
            ["P303", "P306", "P301"],
            ["P307", "P302", "P308"],
        ],
    },
    "Home Host": {
        "primary": ["Home & Living", "Coffee & Kitchen"],
        "secondary": ["Audio & Focus"],
        "anchor_bundles": [
            ["P501", "P502", "P503"],
            ["P504", "P505", "P506"],
            ["P108", "P104", "P502"],
        ],
    },
    "Frequent Flyer": {
        "primary": ["Travel & Carry"],
        "secondary": ["Workspace & Desk", "Audio & Focus"],
        "anchor_bundles": [
            ["P601", "P602", "P208"],
            ["P604", "P605", "P606"],
            ["P603", "P601", "P403"],
        ],
    },
    "Audiophile Minimalist": {
        "primary": ["Audio & Focus", "Workspace & Desk"],
        "secondary": ["Home & Living"],
        "anchor_bundles": [
            ["P401", "P404", "P405"],
            ["P402", "P502", "P203"],
            ["P403", "P406", "P202"],
        ],
    },
}


def generate_all(output_dir: str | Path = "data/raw", n_customers: int = 450, seed: int = SEED) -> dict:
    rng = random.Random(seed)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 1. Write products_raw.csv
    products_by_cat: dict[str, list[tuple]] = {}
    for idx, prod in enumerate(PRODUCTS, start=1):
        products_by_cat.setdefault(prod[2], []).append((idx, *prod))

    products_path = out / "products_raw.csv"
    with products_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["product_num_id", "product_id", "title", "category", "price", "avg_rating", "tags"])
        for idx, (pid, title, cat, price, rating, tags) in enumerate(PRODUCTS, start=1):
            # Inject occasional messy category casing/whitespace to test cleaning
            dirty_cat = cat
            if idx % 9 == 0:
                dirty_cat = f"  {cat.lower()} "
            elif idx % 13 == 0:
                dirty_cat = cat.upper()
            writer.writerow([idx, pid, title, dirty_cat, f"{price:.2f}", rating, tags])

    # 2. Write customers_raw.csv
    persona_names = list(PERSONAS.keys())
    customers = []
    customers_path = out / "customers_raw.csv"
    base_signup = datetime(2025, 1, 10)
    with customers_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "customer_num_id", "customer_id", "full_name", "email",
            "city", "persona_segment", "signup_date", "loyalty_tier"
        ])
        for c_idx in range(1, n_customers + 1):
            cid = f"C{1000 + c_idx}"
            fname = rng.choice(FIRST_NAMES)
            lname = rng.choice(LAST_NAMES)
            full_name = f"{fname} {lname}"
            email = f"{fname.lower()}.{lname.lower()}{c_idx}@example.com"
            city = rng.choice(CITIES)
            persona = persona_names[(c_idx - 1) % len(persona_names)]
            signup = (base_signup + timedelta(days=rng.randint(0, 320))).strftime("%Y-%m-%d")
            tier = rng.choices(["Bronze", "Silver", "Gold"], weights=[0.50, 0.34, 0.16])[0]
            customers.append((c_idx, cid, full_name, persona, tier))
            writer.writerow([c_idx, cid, full_name, email, city, persona, signup, tier])

    # 3. Write transactions_raw.csv with realistic orders + dirty rows
    prod_lookup = {p[0]: (idx, p[1], p[2], p[3]) for idx, p in enumerate(PRODUCTS, start=1)}
    tx_rows = []
    start_date = datetime(2026, 5, 1, 9, 0, 0)
    tx_counter = 10001

    for c_idx, cid, _name, persona, tier in customers:
        spec = PERSONAS[persona]
        # Each customer has 3 to 9 shopping sessions over 6 months
        n_sessions = rng.randint(4, 9) if tier != "Bronze" else rng.randint(2, 6)
        for _ in range(n_sessions):
            session_dt = start_date + timedelta(
                days=rng.randint(0, 195),
                hours=rng.randint(0, 14),
                minutes=rng.randint(0, 59),
            )
            order_id = f"ORD-{tx_counter}"
            # 60% chance to pull from a natural persona bundle, 40% mixed category picks
            if rng.random() < 0.62:
                bundle = list(rng.choice(spec["anchor_bundles"]))
                k = rng.randint(2, len(bundle))
                chosen_pids = rng.sample(bundle, k=k)
                # Occasional cross-sell from secondary category
                if rng.random() < 0.35:
                    sec_cat = rng.choice(spec["secondary"])
                    sec_prod = rng.choice(products_by_cat[sec_cat])[1]
                    if sec_prod not in chosen_pids:
                        chosen_pids.append(sec_prod)
            else:
                pool = []
                for cat in spec["primary"]:
                    pool.extend([p[1] for p in products_by_cat[cat]])
                for cat in spec["secondary"]:
                    pool.extend([p[1] for p in products_by_cat[cat]])
                chosen_pids = rng.sample(pool, k=rng.randint(1, min(3, len(pool))))

            for pid in chosen_pids:
                _, _title, _cat, base_price = prod_lookup[pid]
                event_type = rng.choices(["purchase", "cart", "view"], weights=[0.74, 0.14, 0.12])[0]
                qty = rng.choices([1, 2, 3], weights=[0.80, 0.15, 0.05])[0]
                rating = round(min(5.0, max(2.5, rng.gauss(4.4, 0.48))), 1) if event_type == "purchase" else ""
                discount = rng.choice([0.0, 0.0, 0.0, 0.10, 0.15])
                unit_price = round(base_price * (1.0 - discount), 2)
                ts_str = (
                    session_dt.strftime("%Y-%m-%d %H:%M:%S")
                    if rng.random() > 0.08
                    else session_dt.strftime("%d/%m/%Y %H:%M")
                )
                row = [
                    f"TX-{tx_counter}",
                    order_id,
                    cid,
                    pid,
                    event_type,
                    qty,
                    f"{unit_price:.2f}",
                    rating,
                    ts_str,
                    rng.choice(["web", "ios", "android"]),
                ]
                tx_rows.append(row)

                # Inject ~2.3% duplicate webhook retries
                if rng.random() < 0.023:
                    tx_rows.append(list(row))
                tx_counter += 1

    # Inject realistic dirty defects (~6.5% extra defective rows)
    dirty_samples = []
    n_defects = max(120, int(len(tx_rows) * 0.068))
    all_pids = [p[0] for p in PRODUCTS]
    for i in range(n_defects):
        dt_str = (start_date + timedelta(days=rng.randint(0, 190))).strftime("%Y-%m-%d %H:%M:%S")
        defect_kind = i % 4
        if defect_kind == 0:
            # Missing customer_id (guest checkout drop-off)
            dirty_samples.append([
                f"TX-{tx_counter + i}", f"ORD-ERR-{i}", "", rng.choice(all_pids),
                "purchase", 1, "45.00", "4.0", dt_str, "web",
            ])
        elif defect_kind == 1:
            # Negative / zero quantity return adjustment
            dirty_samples.append([
                f"TX-{tx_counter + i}", f"ORD-RET-{i}", f"C{1000 + rng.randint(1, n_customers)}",
                rng.choice(all_pids), "purchase", rng.choice([-2, -1, 0]), "59.00", "", dt_str, "ios",
            ])
        elif defect_kind == 2:
            # Price outlier / test corruption
            dirty_samples.append([
                f"TX-{tx_counter + i}", f"ORD-TST-{i}", f"C{1000 + rng.randint(1, n_customers)}",
                rng.choice(all_pids), "purchase", 1, rng.choice(["-15.00", "99999.00"]), "5.0", dt_str, "web",
            ])
        else:
            # Missing product_id
            dirty_samples.append([
                f"TX-{tx_counter + i}", f"ORD-NULL-{i}", f"C{1000 + rng.randint(1, n_customers)}",
                "", "view", 1, "0.00", "", dt_str, "android",
            ])

    tx_rows.extend(dirty_samples)
    rng.shuffle(tx_rows)

    tx_path = out / "transactions_raw.csv"
    with tx_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "transaction_id", "order_id", "customer_id", "product_id",
            "event_type", "quantity", "unit_price", "rating", "event_timestamp", "channel"
        ])
        writer.writerows(tx_rows)

    summary = {
        "customers_generated": n_customers,
        "products_generated": len(PRODUCTS),
        "raw_transactions_generated": len(tx_rows),
        "output_dir": str(out),
    }
    return summary


if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    info = generate_all()
    print("Generated raw dataset:", info)
