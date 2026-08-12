"""
Data Source Service
===================
Fetches procurement event data from configured data source.

DATA_SOURCE env var controls which backend is used:

  "demo"  → Free public APIs (fakestoreapi + randomuser + frankfurter)
            No credentials needed. Used on Streamlit Cloud.

  "ariba" → SAP Ariba Open APIs (production)
            Requires: ARIBA_API_KEY, ARIBA_CLIENT_ID,
                      ARIBA_CLIENT_SECRET, ARIBA_REALM

  "mock"  → Fully offline hardcoded data (unit tests only)

To switch to Ariba:
  1. Set DATA_SOURCE=ariba in your .env or Streamlit secrets
  2. Add Ariba credentials to .env / Streamlit secrets
  3. Zero code changes needed — same output schema guaranteed
"""

import os
import httpx
import random
import hashlib
import logging
from typing import Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

DATA_SOURCE = os.getenv("DATA_SOURCE", "demo")   # demo | ariba | mock

# ── Ariba credentials (only needed when DATA_SOURCE=ariba) ────────────────────
ARIBA_BASE_URL      = os.getenv("ARIBA_BASE_URL", "https://openapi.ariba.com")
ARIBA_API_KEY       = os.getenv("ARIBA_API_KEY", "")
ARIBA_REALM         = os.getenv("ARIBA_REALM", "")
ARIBA_CLIENT_ID     = os.getenv("ARIBA_CLIENT_ID", "")
ARIBA_CLIENT_SECRET = os.getenv("ARIBA_CLIENT_SECRET", "")
ARIBA_TOKEN_URL     = os.getenv("ARIBA_TOKEN_URL", "https://api.ariba.com/v2/oauth/token")

# ── Free API endpoints ─────────────────────────────────────────────────────────
FAKESTORE_URL  = "https://fakestoreapi.com"
RANDOMUSER_URL = "https://randomuser.me/api"
FRANKFURTER_URL = "https://api.frankfurter.app"

# ── Commodity catalogue (maps FakeStore categories → procurement terms) ────────
CATEGORY_MAP = {
    "electronics":        {"label": "IT Hardware & Electronics",  "unit": "Units",   "qty_range": (50, 500)},
    "jewelery":           {"label": "Office Accessories",         "unit": "Units",   "qty_range": (100, 1000)},
    "men's clothing":     {"label": "Uniforms & Workwear",        "unit": "Units",   "qty_range": (200, 2000)},
    "women's clothing":   {"label": "Corporate Apparel",          "unit": "Units",   "qty_range": (200, 2000)},
}

DEPARTMENTS = [
    "IT Infrastructure", "Operations", "Facilities Management",
    "Human Resources", "Finance", "Procurement", "Supply Chain",
    "Research & Development", "Administration", "Corporate Services",
]


class DataSourceService:
    """
    Unified data source — demo APIs today, Ariba tomorrow.
    All methods return the same normalised schema regardless of source.
    """

    def __init__(self):
        self.source = DATA_SOURCE
        self._ariba_token: Optional[str] = None

    async def get_event_details(self, event_id: str) -> dict:
        """Main entry point — routes to correct backend."""
        logger.info(f"Fetching event {event_id} via source={self.source}")
        if self.source == "ariba":
            return await self._fetch_ariba(event_id)
        elif self.source == "mock":
            return self._offline_mock(event_id)
        else:
            return await self._fetch_demo(event_id)

    # ═══════════════════════════════════════════════════════════════════════════
    # DEMO MODE  — Free public APIs, fully dynamic, no hardcoded records
    # ═══════════════════════════════════════════════════════════════════════════

    async def _fetch_demo(self, event_id: str) -> dict:
        """
        Builds a realistic procurement event from free public APIs.

        Strategy:
          - Use event_id as a deterministic seed so the same ID always
            returns the same commodity/qty (reproducible demos).
          - Fetch LIVE product data from FakeStore API.
          - Fetch LIVE supplier names from RandomUser API.
          - Fetch LIVE USD→INR rate from Frankfurter API.

        Resilience: on a locked-down/corporate network, one or more of these
        domains may be blocked by a proxy that returns an empty/null 200
        response instead of a normal error. Any failure here (timeout,
        non-2xx, null/malformed body) falls back to offline demo data so
        the app never crashes — it just quietly uses synthetic data instead.
        """
        seed = int(hashlib.md5(event_id.encode()).hexdigest(), 16) % 10000

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                # 1. Fetch product categories (live)
                categories = list(CATEGORY_MAP.keys())
                cat_resp = await client.get(f"{FAKESTORE_URL}/products/categories")
                cat_json = self._safe_json(cat_resp)
                if isinstance(cat_json, list) and cat_json:
                    categories = cat_json

                # 2. Pick category deterministically from event_id seed
                cat = categories[seed % len(categories)]
                cat_info = CATEGORY_MAP.get(cat, {"label": str(cat).title(), "unit": "Units", "qty_range": (100, 500)})

                # 3. Fetch products in that category (live prices)
                prod_resp = await client.get(f"{FAKESTORE_URL}/products/category/{cat}")
                prod_json = self._safe_json(prod_resp)
                products = prod_json if isinstance(prod_json, list) else []

                # 4. Fetch supplier names (live, randomised)
                n_suppliers_invited = 3 + (seed % 4)        # 3-6 suppliers
                n_participated = max(2, n_suppliers_invited - (seed % 2))
                user_resp = await client.get(
                    f"{RANDOMUSER_URL}/?results={n_participated}&nat=in,gb,us&seed={seed}"
                )
                user_json = self._safe_json(user_resp)
                users = user_json.get("results", []) if isinstance(user_json, dict) else []

                # 5. Fetch live USD → INR exchange rate
                fx_resp = await client.get(f"{FRANKFURTER_URL}/latest?from=USD&to=INR")
                fx_json = self._safe_json(fx_resp)
                usd_to_inr = 83.5   # fallback
                if isinstance(fx_json, dict):
                    rates = fx_json.get("rates")
                    if isinstance(rates, dict) and "INR" in rates:
                        usd_to_inr = rates["INR"]

            event = self._build_event(
                event_id=event_id,
                seed=seed,
                cat_info=cat_info,
                products=products,
                users=users,
                usd_to_inr=usd_to_inr,
                n_invited=n_suppliers_invited,
            )
            # If the live supplier API was blocked/empty, we'd otherwise
            # produce an event with zero bids — better to use offline mock.
            if not event.get("bid_summary"):
                logger.warning(f"No live supplier data available for {event_id} — using offline mock")
                return self._offline_mock(event_id)
            return event

        except Exception as e:
            logger.warning(f"Live demo API fetch failed for {event_id} ({e}) — using offline mock")
            return self._offline_mock(event_id)

    @staticmethod
    def _safe_json(resp):
        """Parse response JSON defensively — returns None on non-2xx, empty/null body, or malformed JSON."""
        if resp.status_code != 200:
            return None
        try:
            return resp.json()
        except ValueError:
            return None

    def _build_event(self, event_id, seed, cat_info, products, users, usd_to_inr, n_invited) -> dict:
        """Assemble normalised event dict from fetched API data."""
        rng = random.Random(seed)

        # Quantity from category range
        qty_min, qty_max = cat_info["qty_range"]
        quantity = rng.randint(qty_min, qty_max)

        # Department
        department = DEPARTMENTS[seed % len(DEPARTMENTS)]

        # Project owner from RandomUser
        if users:
            owner_data = users[0]["name"]
            project_owner = f"{owner_data['first']} {owner_data['last']}"
        else:
            project_owner = "Procurement Manager"

        # Event dates
        start_date = (datetime.now() - timedelta(days=30 + seed % 30)).strftime("%Y-%m-%d")
        end_date   = (datetime.now() - timedelta(days=seed % 10)).strftime("%Y-%m-%d")

        # Build supplier bids from live product prices
        suppliers = []
        for i, user in enumerate(users):
            name = user["name"]
            company_suffixes = ["Pvt Ltd", "Solutions", "Enterprises", "Corp", "Technologies"]
            sup_name = f"{name['last']} {company_suffixes[i % len(company_suffixes)]}"

            # Base price from real product if available, else synthetic
            if products:
                prod = products[i % len(products)]
                base_usd = prod["price"]
            else:
                base_usd = 50 + rng.uniform(10, 200)

            # Convert to INR and scale by quantity context
            scale = max(1, quantity // 10)
            unit_price_inr = round(base_usd * usd_to_inr * (0.9 + rng.uniform(0, 0.3)), 2)
            tech_score = rng.randint(75, 98)

            suppliers.append({
                "supplier_name": sup_name,
                "unit_price": unit_price_inr,
                "currency": "INR",
                "total_value": round(unit_price_inr * quantity, 2),
                "technical_score": tech_score,
                "technical_qualified": tech_score >= 78,
            })

        # Sort by unit price ascending (L1 = cheapest qualified)
        qualified = [s for s in suppliers if s["technical_qualified"]]
        non_qualified = [s for s in suppliers if not s["technical_qualified"]]
        bid_summary = sorted(qualified, key=lambda x: x["unit_price"]) + non_qualified

        return {
            "event_id":             event_id,
            "event_title":          f"Procurement of {cat_info['label']} — {event_id}",
            "commodity":            cat_info["label"],
            "quantity":             quantity,
            "unit":                 cat_info["unit"],
            "department":           department,
            "project_owner":        project_owner,
            "suppliers_invited":    n_invited,
            "suppliers_participated": len(users),
            "bid_summary":          bid_summary,
            "recommended_supplier": bid_summary[0] if bid_summary else None,
            "event_start_date":     start_date,
            "event_end_date":       end_date,
            "data_source":          "demo",
            "usd_to_inr_rate":      usd_to_inr,
        }

    # ═══════════════════════════════════════════════════════════════════════════
    # ARIBA MODE  — Production SAP Ariba Open APIs
    # Replace DATA_SOURCE=demo with DATA_SOURCE=ariba to activate.
    # ═══════════════════════════════════════════════════════════════════════════

    async def _fetch_ariba(self, event_id: str) -> dict:
        """
        Fetch from SAP Ariba Open APIs.
        Schema of returned dict is IDENTICAL to _fetch_demo output.
        """
        token = await self._get_ariba_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "apiKey": ARIBA_API_KEY,
            "X-ARIBA-NETWORK-ID": ARIBA_REALM,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            event   = (await client.get(f"{ARIBA_BASE_URL}/api/sourcing/v1/events/{event_id}", headers=headers)).json()
            sups    = (await client.get(f"{ARIBA_BASE_URL}/api/sourcing/v1/events/{event_id}/suppliers", headers=headers)).json().get("suppliers", [])
            bids    = (await client.get(f"{ARIBA_BASE_URL}/api/sourcing/v1/events/{event_id}/bids", headers=headers)).json().get("bids", [])
            scores_r = await client.get(f"{ARIBA_BASE_URL}/api/sourcing/v1/events/{event_id}/scores", headers=headers)
            scores  = scores_r.json().get("scores", []) if scores_r.status_code == 200 else []

        sup_map   = {s["supplierId"]: s["name"] for s in sups}
        score_map = {s["supplierId"]: s.get("totalScore") for s in scores}

        bid_summary = sorted([
            {
                "supplier_name":      sup_map.get(b["supplierId"], b["supplierId"]),
                "unit_price":         b.get("unitPrice", 0),
                "currency":           b.get("currency", "INR"),
                "total_value":        b.get("totalValue", 0),
                "technical_score":    score_map.get(b["supplierId"]),
                "technical_qualified": b.get("technicallyQualified", True),
            }
            for b in bids
        ], key=lambda x: x["unit_price"])

        return {
            "event_id":               event.get("eventId"),
            "event_title":            event.get("title"),
            "commodity":              event.get("commodity"),
            "quantity":               event.get("quantity"),
            "unit":                   event.get("unit", "Units"),
            "department":             event.get("department"),
            "project_owner":          event.get("projectOwner"),
            "suppliers_invited":      event.get("suppliersInvited", len(sups)),
            "suppliers_participated": len(bids),
            "bid_summary":            bid_summary,
            "recommended_supplier":   bid_summary[0] if bid_summary else None,
            "event_start_date":       event.get("startDate"),
            "event_end_date":         event.get("endDate"),
            "data_source":            "ariba",
            "usd_to_inr_rate":        None,
        }

    async def _get_ariba_token(self) -> str:
        if self._ariba_token:
            return self._ariba_token
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                ARIBA_TOKEN_URL,
                data={"grant_type": "client_credentials",
                      "client_id": ARIBA_CLIENT_ID,
                      "client_secret": ARIBA_CLIENT_SECRET},
            )
            resp.raise_for_status()
            self._ariba_token = resp.json()["access_token"]
        return self._ariba_token

    # ═══════════════════════════════════════════════════════════════════════════
    # MOCK MODE  — Fully offline (unit tests)
    # ═══════════════════════════════════════════════════════════════════════════

    def _offline_mock(self, event_id: str) -> dict:
        return {
            "event_id":               event_id,
            "event_title":            f"Procurement of IT Hardware — {event_id}",
            "commodity":              "IT Hardware (Laptops)",
            "quantity":               500,
            "unit":                   "Units",
            "department":             "IT Infrastructure",
            "project_owner":          "Rajesh Kumar",
            "suppliers_invited":      5,
            "suppliers_participated": 3,
            "bid_summary": [
                {"supplier_name": "TechCorp Solutions Pvt Ltd", "unit_price": 49500, "currency": "INR", "total_value": 24750000, "technical_score": 92, "technical_qualified": True},
                {"supplier_name": "DigiWorld Enterprises",      "unit_price": 51200, "currency": "INR", "total_value": 25600000, "technical_score": 88, "technical_qualified": True},
                {"supplier_name": "GlobalTech Corp",            "unit_price": 52000, "currency": "INR", "total_value": 26000000, "technical_score": 85, "technical_qualified": True},
            ],
            "recommended_supplier": {"supplier_name": "TechCorp Solutions Pvt Ltd", "unit_price": 49500, "currency": "INR", "total_value": 24750000, "technical_score": 92, "technical_qualified": True},
            "event_start_date":    "2026-03-01",
            "event_end_date":      "2026-04-15",
            "data_source":         "mock",
            "usd_to_inr_rate":     None,
        }
