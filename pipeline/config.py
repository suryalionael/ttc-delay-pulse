API_BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca"

RESOURCES: dict[str, str] = {
    "subway": "6088e14f-e46e-4f5c-9daa-dea1359ad396",
    "bus": "c3451ac9-c04a-4645-bd80-0e2a3b7d7199",
    "subway_codes": "9e9efbb6-3a2f-4934-ac94-9150ecaeb548",
    "bus_codes": "816f2214-97e2-4c4b-820e-24b425ed08e0",
}

PACKAGES: dict[str, str] = {
    "subway": "ttc-subway-delay-data",
    "bus": "ttc-bus-delay-data",
}

REQUIRED_COLUMNS: dict[str, set[str]] = {
    "subway": {"Date", "Time", "Station", "Line", "Code", "Min Delay"},
    "bus": {"Date", "Time", "Station", "Line", "Code", "Min Delay"},
    "subway_codes": {"CODE", "DESCRIPTION"},
    "bus_codes": {"CODE", "DESCRIPTION"},
}

TIMEOUT_SECONDS = 120.0
USER_AGENT = "ttc-delay-pulse"
RETRIES = 3
