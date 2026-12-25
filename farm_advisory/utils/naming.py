"""Financial-year numbering for the farmer records.

``.FYS.`` in a naming series becomes the Indian financial year (April to
March) of the record's own date, as ``26-27``: CCV-.FYS.- gives
CCV-26-27-00001, and the count starts again at 00001 every 1 April.
ERPNext's own ``.FY.`` needs Fiscal Year records and a company, which these
records do not carry.
"""

from frappe.utils import getdate

# The date each record is numbered by (all default to today).
DATE_FIELDS = ("visit_date", "posting_date")

SERIES = {
	"Crop Consultation": "CCV-.FYS.-",
	"Spray Schedule": "SPS-.FYS.-",
	"Basal Dose Recommendation": "BDR-.FYS.-",
}
OLD_SERIES = {
	"Crop Consultation": "CCV-.YYYY.-",
	"Spray Schedule": "SPS-.YYYY.-",
	"Basal Dose Recommendation": "BDR-.YYYY.-",
}


def fy_short(date=None):
	d = getdate(date)
	start = d.year if d.month >= 4 else d.year - 1
	return f"{start % 100:02d}-{(start + 1) % 100:02d}"


def financial_year(doc, variable=None):
	"""``naming_series_variables`` hook for ``FYS``."""
	date = None
	if doc:
		for f in DATE_FIELDS:
			if doc.get(f):
				date = doc.get(f)
				break
	return fy_short(date)
