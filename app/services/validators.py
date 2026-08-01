"""Server-side validation for Revived customer and project fields."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from flask import current_app

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
NAME_MIN_LETTERS = 2

US_STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
    "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "DC": "District of Columbia",
}

COMMON_DOMAIN_TYPOS = {
    "gmial.com": "gmail.com",
    "gmal.com": "gmail.com",
    "yaho.com": "yahoo.com",
    "outlok.com": "outlook.com",
    "hotmal.com": "hotmail.com",
    "hotmial.com": "hotmail.com",
}

DISPOSABLE_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com",
    "tempmail.com", "yopmail.com", "trashmail.com",
}

REJECTED_NAME_TOKENS = {"test", "unknown", "n/a", "na", "asdf", "xxx"}
REJECTED_CITY_TOKENS = {
    "usa", "us", "u.s.", "united states", "united states of america", "america",
    "city", "state", "unknown", "test", "n/a", "na", "none", "all usa", "anywhere",
}

US_STATE_CODES = {
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY","DC",
}


class ValidationResult:
    def __init__(self, valid, value=None, message=None, suggestion=None):
        self.valid = valid
        self.value = value
        self.message = message
        self.suggestion = suggestion

    def to_dict(self):
        return {
            "valid": self.valid,
            "value": self.value,
            "message": self.message,
            "suggestion": self.suggestion,
        }


def validate_name(raw: str) -> ValidationResult:
    name = (raw or "").strip()
    if not name:
        return ValidationResult(False, message="Please enter your first and last name.")

    letters_only = re.sub(r"[^A-Za-z]", "", name)
    if len(letters_only) < NAME_MIN_LETTERS:
        return ValidationResult(False, message="Please enter your first and last name.")

    if any(ch.isdigit() for ch in name):
        return ValidationResult(False, message="Names cannot contain numbers.")

    if re.search(r"https?://|www\.|@", name):
        return ValidationResult(False, message="Please enter your name, not a link or email address.")

    if re.search(r"(.)\1{3,}", name):  # repeated symbol/char run
        return ValidationResult(False, message="Please enter a valid name.")

    if name.lower().strip() in REJECTED_NAME_TOKENS:
        return ValidationResult(False, message="Please enter your full name.")

    if not re.match(r"^[A-Za-z' \-.]+$", name):
        return ValidationResult(False, message="Please enter a valid name using letters only.")

    if len(name.split()) < 2:
        return ValidationResult(False, message="Please enter both first and last name.")

    return ValidationResult(True, value=name.title() if name.islower() else name)


def validate_email(raw: str) -> ValidationResult:
    email = (raw or "").strip().lower()
    if not EMAIL_RE.match(email):
        return ValidationResult(
            False, message="Please enter a valid email address, such as name@example.com."
        )

    domain = email.split("@")[-1]

    if domain in COMMON_DOMAIN_TYPOS:
        corrected = email.rsplit("@", 1)[0] + "@" + COMMON_DOMAIN_TYPOS[domain]
        return ValidationResult(False, value=email, suggestion=corrected,
                                 message=f"Did you mean {corrected}?")

    if domain in DISPOSABLE_DOMAINS:
        return ValidationResult(
            False,
            message="Please provide an email address where the team can reliably "
                    "contact you about your service request.",
        )

    return ValidationResult(True, value=email)


def validate_us_phone(raw: str) -> ValidationResult:
    digits = re.sub(r"\D", "", raw or "")

    # Accept 10-digit, or 1 + 10-digit
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]

    if len(digits) != 10:
        return ValidationResult(False, message="Please enter a valid 10-digit US telephone number.")

    area_code = digits[:3]
    if area_code[0] in "01":
        return ValidationResult(False, message="Please enter a valid 10-digit US telephone number.")

    if len(set(digits)) == 1:  # all identical digits, e.g. 1111111111
        return ValidationResult(False, message="Please enter a valid 10-digit US telephone number.")

    if digits in {"1234567890", "0123456789", "9876543210"}:
        return ValidationResult(False, message="Please enter a valid 10-digit US telephone number.")

    e164 = f"+1{digits}"
    display = f"({digits[0:3]}) {digits[3:6]}-{digits[6:10]}"
    return ValidationResult(True, value=e164, message=display)


def validate_state(state_code: str) -> ValidationResult:
    code = (state_code or "").strip().upper()
    if code not in US_STATE_CODES:
        return ValidationResult(False, message="Please select a valid US state.")
    return ValidationResult(True, value=code)


def validate_zip(zip_code: str) -> ValidationResult:
    z = (zip_code or "").strip()
    if not re.match(r"^\d{5}(-\d{4})?$", z):
        return ValidationResult(False, message="Please enter a valid 5-digit ZIP or ZIP+4 code.")
    return ValidationResult(True, value=z)


def is_us_state(city: str, state: str) -> bool:
    """Placeholder for a real city/state/ZIP gazetteer lookup (e.g. USPS or Zippopotam.us API)."""
    return state.upper() in US_STATE_CODES


def lookup_us_zip(zip_code: str) -> ValidationResult:
    """Look up a US ZIP code and return official city/state suggestions.

    The public API is used only as an enhancement. If it is temporarily
    unavailable, the lead flow can continue with manual-review status.
    """
    zip_result = validate_zip(zip_code)
    if not zip_result.valid:
        return zip_result
    normalized_zip = zip_result.value[:5]
    if normalized_zip == "00000":
        return ValidationResult(False, message="Please enter a valid US ZIP code.")

    if not current_app.config.get("REMOTE_ZIP_VALIDATION", True):
        return ValidationResult(
            True,
            value={
                "zip": zip_result.value, "state": None, "state_name": None,
                "places": [], "validation_status": "Requires Manual Review",
            },
        )

    url = f"https://api.zippopotam.us/us/{urllib.parse.quote(normalized_zip)}"
    try:
        with urllib.request.urlopen(
            url, timeout=current_app.config.get("ZIP_VALIDATION_TIMEOUT", 4.0)
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        places = payload.get("places", [])
        if not places:
            return ValidationResult(False, message="This ZIP code could not be verified as a valid US ZIP code.")
        state = (places[0].get("state abbreviation") or "").upper()
        names = list(dict.fromkeys(p.get("place name", "").strip() for p in places if p.get("place name")))
        return ValidationResult(
            True,
            value={
                "zip": zip_result.value,
                "state": state,
                "state_name": places[0].get("state"),
                "places": names,
                "validation_status": "Validated",
            },
        )
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return ValidationResult(False, message="This ZIP code could not be verified as a valid US ZIP code.")
        return ValidationResult(
            True,
            value={
                "zip": zip_result.value, "state": None, "state_name": None,
                "places": [], "validation_status": "Requires Manual Review",
            },
            message="The ZIP lookup service is temporarily unavailable. Please enter the city and state manually.",
        )
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return ValidationResult(
            True,
            value={
                "zip": zip_result.value, "state": None, "state_name": None,
                "places": [], "validation_status": "Requires Manual Review",
            },
            message="The ZIP lookup service is temporarily unavailable. Please enter the city and state manually.",
        )


def validate_location(city: str, state_code: str, zip_code: str | None = None) -> ValidationResult:
    """Validate only the customer-provided city and state.

    ZIP lookup was intentionally removed from the public lead flow. The team can
    confirm the precise project address during follow-up.
    """
    city_value = re.sub(r"\s+", " ", (city or "").strip())
    city_key = city_value.lower().strip(" .")
    letter_count = len(re.sub(r"[^A-Za-z]", "", city_value))
    if (
        letter_count < 2
        or not re.match(r"^[A-Za-z .'-]+$", city_value)
        or city_key in REJECTED_CITY_TOKENS
    ):
        return ValidationResult(False, message="Please enter a real US city name.")

    state_result = validate_state(state_code)
    if not state_result.valid:
        return state_result
    if city_key in {state_result.value.lower(), US_STATE_NAMES[state_result.value].lower()}:
        return ValidationResult(False, message="Please enter the city name separately from the state.")

    return ValidationResult(True, value={
        "city": city_value.title(),
        "state": state_result.value,
        "zip": "",
        "county": None,
        "validated": False,
        "validation_status": "City and State Provided",
        "matched_places": [],
    })

def _city_equivalent(left: str, right: str) -> bool:
    def norm(value):
        value = (value or "").lower().strip()
        replacements = {
            "saint": "st", "fort": "ft", "mount": "mt",
            "township": "twp", "centre": "center",
        }
        for source, target in replacements.items():
            value = re.sub(rf"\b{source}\b", target, value)
        value = re.sub(r"\bcity\b$", "", value).strip()
        return re.sub(r"[^a-z0-9]", "", value)
    return norm(left) == norm(right)


def validate_contact_preference(day: str, time_value: str, time_zone: str) -> ValidationResult:
    allowed_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "No Preference"}
    canonical_times = {
        "7:00 am to 9:00 am": "7:00 AM to 9:00 AM",
        "9:00 am to 11:00 am": "9:00 AM to 11:00 AM",
        "11:00 am to 1:00 pm": "11:00 AM to 1:00 PM",
        "1:00 pm to 3:00 pm": "1:00 PM to 3:00 PM",
        "3:00 pm to 5:30 pm": "3:00 PM to 5:30 PM",
        "no preference": "No Preference",
    }
    clean_day = (day or "").strip().title()
    clean_time = re.sub(r"\s+", " ", (time_value or "").strip())
    clean_zone = (time_zone or "").strip()
    if clean_day not in allowed_days:
        return ValidationResult(False, message="Please select an available callback day.")

    # Accept the approved time ranges regardless of text casing. This also keeps
    # older saved sessions valid when they contain uppercase 'TO'.
    canonical_time = canonical_times.get(clean_time.lower())
    if canonical_time is None:
        custom_match = re.fullmatch(r"(0?[1-9]|1[0-2]):([0-5][0-9])\s*(AM|PM)", clean_time, re.I)
        if not custom_match:
            return ValidationResult(False, message="Please select an available callback time or enter a valid time such as 2:30 PM.")
        canonical_time = f"{int(custom_match.group(1))}:{custom_match.group(2)} {custom_match.group(3).upper()}"

    allowed_zones = {"Eastern Time", "Central Time", "Mountain Time", "Pacific Time", "Alaska Time", "Hawaii Time"}
    if clean_zone not in allowed_zones:
        return ValidationResult(False, message="Please select an available US callback time zone.")
    return ValidationResult(True, value={"day": clean_day, "time": canonical_time, "time_zone": clean_zone})


def validate_url(raw: str) -> ValidationResult:
    value = (raw or "").strip()
    try:
        parsed = urllib.parse.urlparse(value)
    except ValueError:
        return ValidationResult(False, message="Please enter a valid http or https link.")
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ValidationResult(False, message="Please enter a valid link beginning with http:// or https://.")
    if parsed.hostname in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}:
        return ValidationResult(False, message="Local or private links cannot be submitted.")
    return ValidationResult(True, value=value)
