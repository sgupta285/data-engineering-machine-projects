import json
from csv import DictReader
from io import TextIOWrapper
from zipfile import ZipFile

race_lookup = {
    "1": "American Indian or Alaska Native",
    "2": "Asian",
    "21": "Asian Indian",
    "22": "Chinese",
    "23": "Filipino",
    "24": "Japanese",
    "25": "Korean",
    "26": "Vietnamese",
    "27": "Other Asian",
    "3": "Black or African American",
    "4": "Native Hawaiian or Other Pacific Islander",
    "41": "Native Hawaiian",
    "42": "Guamanian or Chamorro",
    "43": "Samoan",
    "44": "Other Pacific Islander",
    "5": "White",
}

with open("banks.json") as f:
    banks = json.load(f)


def _first_present(d, *keys, default=None):
    """Return d[k] for the first present key, else default."""
    for k in keys:
        if k in d:
            return d[k]
    return default


class Applicant:
    def __init__(self, age, race_codes):
        self.age = age
        self.race = set()
        for r in race_codes:
            if r is None:
                continue
            s = str(r).strip()
            if s in race_lookup:
                self.race.add(race_lookup[s])

    def lower_age(self):
        """Return the lower bound of the age bucket as int."""
        s = str(self.age).strip()
        if not s or s.upper() == "NA" or s == "9999":
            return 0
        if s.startswith("<"):
            return int(s[1:])
        if s.startswith(">"):
            return int(s[1:])
        if "-" in s:
            lo, _ = s.split("-", 1)
            return int(lo)
        return int(float(s))

    def __lt__(self, other):
        return self.lower_age() < other.lower_age()

    def __repr__(self):
        return f"Applicant({self.age!r}, {sorted(self.race)})"

    def __str__(self):
        return self.__repr__()


class Loan:
    def __init__(self, values):
        # numeric fields
        self.loan_amount = self._get_helper(values, "loan_amount")
        self.property_value = self._get_helper(values, "property_value")
        self.interest_rate = self._get_helper(values, "interest_rate")

        # age fields (handle multiple possible headers)
        app_age = _first_present(values, "applicant_age", "applicant_age_value", default="NA")
        co_age = _first_present(
            values, "co-applicant_age", "co_applicant_age", "co_applicant_age_value", default="NA"
        )

        # race code collectors (supports hyphen/underscore variants)
        def collect_codes(prefix_variants):
            out = []
            for i in range(1, 6):
                val = None
                for pref in prefix_variants:
                    key = f"{pref}{i}"
                    if key in values:
                        val = values[key]
                        break
                if val and str(val).strip() and str(val).upper() not in {"NA", "EXEMPT"}:
                    out.append(str(val).strip())
            return out

        app_race = collect_codes(["applicant_race-", "applicant_race_"])
        co_race = collect_codes(["co-applicant_race-", "co_applicant_race_"])

        # build applicants list
        self.applicants = []
        if app_age and str(app_age).strip():
            self.applicants.append(Applicant(app_age, app_race))

        # DO NOT add co-applicant when age is NA/empty/9999 (9999 = no co-applicant)
        co_age_str = str(co_age).strip() if co_age is not None else ""
        if co_age_str and co_age_str.upper() != "NA" and co_age_str != "9999":
            self.applicants.append(Applicant(co_age_str, co_race))

    def yearly_amounts(self, yearly_payment):
        """
        Yield starting balance first, then apply interest and subtract payment.
        Stops when balance would drop to <= 0 after an update.
        """
        assert self.interest_rate > 0
        assert self.loan_amount > 0
        r = self.interest_rate / 100.0
        bal = float(self.loan_amount)

        # Yield starting balance (matches tester expectations)
        yield bal

        # Safety cap to avoid infinite loops if payment is too small
        for _ in range(10000):
            bal = bal * (1.0 + r) - float(yearly_payment)
            if bal <= 0:
                break
            yield bal

    def _get_helper(self, values, attr):
        """Return float(value) or -1.0 when value is 'NA'/'Exempt'/missing/empty."""
        raw = _first_present(values, attr, default=None)
        if raw is None:
            return -1.0
        s = str(raw).strip()
        if s == "" or s.upper() in {"NA", "EXEMPT"}:
            return -1.0
        try:
            return float(s)
        except ValueError:
            return -1.0

    def __str__(self):
        return f"<Loan: {self.interest_rate}% on ${self.loan_amount} with {len(self.applicants)} applicant(s)>"

    def __repr__(self):
        return self.__str__()


class Bank:
    def __init__(self, name):
        self.name = name
        self.lei = None
        self.loans = []

        # look up LEI from banks.json (support list or dict)
        if isinstance(banks, list):
            for b in banks:
                if str(b.get("name", "")).strip() == name:
                    self.lei = b.get("lei")
                    break
        elif isinstance(banks, dict):
            self.lei = banks.get(name)

        assert self.lei is not None, f"Bank '{name}' not found in banks.json"

        # read the Wisconsin CSV from wi.zip
        with ZipFile("wi.zip") as zf:
            csv_name = None
            for nm in zf.namelist():
                if nm.lower().endswith(".csv"):
                    csv_name = nm
                    break
            assert csv_name is not None, "Could not find CSV inside wi.zip"

            with zf.open(csv_name, "r") as f:
                rdr = DictReader(TextIOWrapper(f, encoding="utf-8"))
                for row in rdr:
                    row_lei = _first_present(row, "lei", "LEI", default=None)
                    if row_lei == self.lei:
                        self.loans.append(Loan(row))

    def __len__(self):
        return len(self.loans)

    def __getitem__(self, idx):
        return self.loans[idx]
