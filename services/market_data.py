
"""Agricultural market data service for SmartProcure."""

from pathlib import Path
import pandas as pd


REQUIRED_COLUMNS = [
    "state",
    "district",
    "market",
    "commodity",
    "variety",
    "grade",
    "arrival_date",
    "min_price",
    "max_price",
    "modal_price",
]


class MarketDataService:
    def __init__(self, project_root: Path):
        self.data_path = (
            Path(project_root)
            / "data"
            / "smartprocure_agricultural_market_data_cleaned.csv"
        )

    
    def load_data(self):
        """Load and validate agricultural market data from ZIP."""

        zip_path = self.data_path.with_name(
            "smartprocure_agricultural_market_data_cleaned-compressed.zip"
        )

        if not zip_path.exists():
            raise FileNotFoundError(
            f"Market dataset ZIP not found: {zip_path}"
            )

        df = pd.read_csv(zip_path, compression="zip")

        missing_columns = [
            col for col in REQUIRED_COLUMNS
            if col not in df.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Dataset is missing columns: {missing_columns}"
            )

        df = df[REQUIRED_COLUMNS].copy()

        for col in [
            "state", "district", "market",
            "commodity", "variety", "grade"
        ]:
            df[col] = df[col].astype("string").str.strip()

        df["arrival_date"] = pd.to_datetime(
            df["arrival_date"], errors="coerce"
        )

        for col in ["min_price", "max_price", "modal_price"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df = df.dropna(subset=REQUIRED_COLUMNS)

        return df


    def get_summary(self):
        df = self.load_data()

        return {
            "total_records": int(len(df)),
            "states": int(df["state"].nunique()),
            "districts": int(df["district"].nunique()),
            "markets": int(df["market"].nunique()),
            "commodities": int(df["commodity"].nunique()),
            "arrival_date": df["arrival_date"].max().strftime("%Y-%m-%d"),
        }
    
    
    def get_filter_options(self, state=None):
        """Return filter options, optionally limited to one state."""
        df = self.load_data()

        if state:
            df = df[
                df["state"].str.casefold() == state.casefold()
            ]

        return {
            "states": sorted(
                self.load_data()["state"].dropna().unique().tolist()
            ),
            "commodities": sorted(
                self.load_data()["commodity"].dropna().unique().tolist()
            ),
            "districts": sorted(
                df["district"].dropna().unique().tolist()
            ),
        }

    def get_market_data(
        self,
        state=None,
        district=None,
        commodity=None,
        limit=100,
        offset=0,
    ):
        df = self.load_data()

        if state:
            df = df[df["state"].str.casefold() == state.casefold()]

        if district:
            df = df[df["district"].str.casefold() == district.casefold()]

        if commodity:
            df = df[
                df["commodity"].str.casefold() == commodity.casefold()
            ]

        total = len(df)

        df = df.sort_values(
            ["arrival_date", "state", "market"],
            ascending=[False, True, True],
        )

        df = df.iloc[offset:offset + limit].copy()
        df["arrival_date"] = df["arrival_date"].dt.strftime("%Y-%m-%d")

        return {
            "total_matching_records": int(total),
            "limit": limit,
            "offset": offset,
            "records": df.to_dict(orient="records"),
        }

    def get_commodity_summary(self, commodity):
        df = self.load_data()

        df = df[
            df["commodity"].str.strip().str.casefold()
            == commodity.strip().casefold()
        ].copy()

        if df.empty:
            return None

        return {
            "commodity": commodity,
            "markets_found": int(df["market"].nunique()),
            "average_modal_price": round(
                float(df["modal_price"].mean()), 2
            ),
            "lowest_market_price": round(
                float(df["modal_price"].min()), 2
            ),
            "highest_market_price": round(
                float(df["modal_price"].max()), 2
            )
        }
   
    def get_market_comparison(self, commodity):
        """Compare the latest available price across markets."""
        df = self.load_data()

        df = df[
            df["commodity"].str.casefold() == commodity.casefold()
        ].copy()

        if df.empty:
            return None

        # Keep the latest available record for each market.
        df = df.sort_values("arrival_date", ascending=False)

        df = df.drop_duplicates(
            subset=["state", "district", "market"],
            keep="first"
        )

        df["arrival_date"] = df["arrival_date"].dt.strftime("%Y-%m-%d")

        df = df.sort_values("modal_price")

        records = df[
            [
                "state",
                "district",
                "market",
                "arrival_date",
                "min_price",
                "max_price",
                "modal_price"
            ]
        ].to_dict(orient="records")

        return {
            "commodity": commodity,
            "markets_compared": len(records),
            "lowest_price": records[0],
            "highest_price": records[-1],
            "markets": records
        }

        if df.empty:
            return None

        return {
            "commodity": commodity,
            "markets_found": int(df["market"].nunique()),
            "average_modal_price": round(
                float(df["modal_price"].mean()), 2
            ),
            "minimum_market_price": float(df["min_price"].min()),
            "maximum_market_price": float(df["max_price"].max()),
        }
