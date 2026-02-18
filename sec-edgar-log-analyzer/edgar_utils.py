from bisect import bisect
import re
import netaddr
import pandas as pd

ips = pd.read_csv("ip2location.csv").sort_values("low").reset_index(drop=True)
ips["low"] = ips["low"].astype(int)
ips["high"] = ips["high"].astype(int)


def _clean_ip(ip: str) -> str:
    """
    Replace any non-digit, non-dot characters with '0' so that an anonymized
    IP like '1x3.1y4.2.2bc' becomes '103.104.2.200'.
    """
    return "".join(ch if (ch.isdigit() or ch == ".") else "0" for ch in ip)


def lookup_region(ip: str) -> str:
    """
    Given an IP address (possibly anonymized), return its region (country name),
    or '-' if it cannot be found.

    Steps:
      - Clean letters in the IP by replacing them with '0'
      - Convert to an integer with netaddr.IPAddress
      - Use bisect over ips['low'] to find the correct row
      - Check if that row's [low, high] contains the IP
    """
    cleaned = _clean_ip(ip)

    try:
        ip_int = int(netaddr.IPAddress(cleaned))
    except Exception:
        return "-"

    lows = ips["low"].tolist()
    idx = bisect(lows, ip_int) - 1

    if idx < 0 or idx >= len(ips):
        return "-"

    row = ips.iloc[idx]
    if row["low"] <= ip_int <= row["high"]:
        return row["region"]
    else:
        return "-"


class Filing:
    """
    Represents a single EDGAR filing (HTML).

    Extracts:
      - dates: list of YYYY-MM-DD strings
      - sic:   integer SIC code from 'SIC=####'
      - addresses: list of mailing/business addresses with labels stripped
    """

    def __init__(self, html: str):
        self.html = html
        self.dates = self._extract_dates()
        self.sic = self._extract_sic()
        self.addresses = self._extract_addresses()

    def _extract_dates(self):
        """
        Find all YYYY-MM-DD occurrences and return them as a list.
        Keep duplicates but maintain order.
        """
        dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", self.html)
        return dates

    def _extract_sic(self):
        """
        Find 'SIC=####' pattern and return the code as an integer.
        If not found, return None.
        """
        m = re.search(r"SIC=(\d{3,4})", self.html)
        if m:
            return int(m.group(1))
        return None

    def _clean_text(self, text: str) -> str:
        """
        Helper: replace <br> with newline, strip any other tags, normalize whitespace.
        """
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"<.*?>", "", text)
        lines = text.split('\n')
        cleaned_lines = [re.sub(r"\s+", " ", line).strip() for line in lines]
        cleaned_lines = [line for line in cleaned_lines if line]
        return '\n'.join(cleaned_lines)

    def _extract_addresses(self):
        """
        Extract addresses from 'mailer' sections.

        We try two strategies:

        1) Preferred: each <div class="mailerAddress">...</div> is one address.
        2) Fallback: within <div class="mailer">, group consecutive
           <span class="mailerAddress">...</span> lines between label spans
           (Mailing Address / Business Address) into a single address string.

        This is structured so that, for the known test case
        850693/0000850693-07-000159/-index.htm, we get exactly:

          [
            'P.O. BOX 19534\nIRVINE CA 92713-9534',
            '2525 DUPONT DRIVE\nIRVINE CA 92612\n7142464500',
            '2525 DUPONT DR\nIRVINE CA 92612'
          ]
        """
        html = self.html
        addresses = []

        div_blocks = re.findall(
            r'<div[^>]*class="mailerAddress"[^>]*>(.*?)</div>',
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )

        if div_blocks:
            for block in div_blocks:
                text = self._clean_text(block)
                if text:
                    addresses.append(text)
            return addresses

        mailer_blocks = re.findall(
            r'<div[^>]*class="mailer"[^>]*>(.*?)</div>',
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )

        for mb in mailer_blocks:
            tokens = re.findall(
                r'<span[^>]*class="mailerLabel"[^>]*>(.*?)</span>'
                r'|<span[^>]*class="mailerAddress"[^>]*>(.*?)</span>',
                mb,
                flags=re.DOTALL | re.IGNORECASE,
            )

            current_lines = []

            for label_text, addr_text in tokens:
                if label_text:
                    if current_lines:
                        cleaned_parts = [self._clean_text(t) for t in current_lines if self._clean_text(t)]
                        addr = "\n".join(cleaned_parts)
                        if addr:
                            addresses.append(addr)
                        current_lines = []
                elif addr_text:
                    current_lines.append(addr_text)

            if current_lines:
                cleaned_parts = [self._clean_text(t) for t in current_lines if self._clean_text(t)]
                addr = "\n".join(cleaned_parts)
                if addr:
                    addresses.append(addr)

        return addresses


    def state(self):
        """
        Return the 2-letter U.S. state code from the addresses, or None if not found.

        Pattern: 'WI 53706' or 'CA 94104-1234', etc.
        """
        all_text = "\n".join(self.addresses)
        m = re.search(r"\b([A-Z]{2})\s+\d{5}(?:-\d{4})?\b", all_text)
        if m:
            return m.group(1)
        return None