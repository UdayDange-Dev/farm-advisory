# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""v5 soil & water test ratings across visits: one row per entered value, rated against the v5 ranges."""

import frappe
from frappe import _

from farm_advisory.agrismart_crop_consultancy.report import consultancy_report_utils as u

from farm_advisory.utils import test_ranges

COLUMNS = [
	("visit_date", _("Visit Date"), "Date", None, 95),
	("consultation", _("Consultation"), "Link", "Crop Consultation", 140),
	("farmer_name", _("Farmer"), "Data", None, 160),
	("village", _("Village"), "Link", "Farm Village", 110),
	("test_group", _("Test"), "Data", None, 70),
	("parameter", _("Parameter"), "Data", None, 170),
	("value", _("Value"), "Float", None, 80),
	("unit", _("Unit"), "Data", None, 80),
	("result", _("Result"), "Data", None, 210),
	("tone", _("Rating"), "Data", None, 80),
	("normal_range", _("Normal Range"), "Data", None, 260),
	("test_lab", _("Lab"), "Data", None, 120),
	("test_sample_date", _("Sample Date"), "Date", None, 95),
]
TONES = {"ok": "Normal", "warn": "Watch", "bad": "Action"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	fields = list(test_ranges.SOIL_FIELDS + test_ranges.WATER_FIELDS) + ["test_lab", "test_sample_date"]
	rows = []
	for c in u.consultations(filters, extra_fields=fields):
		for x in test_ranges.flags(c):
			if filters.get("test_group") and x["group"] != filters.test_group.lower():
				continue
			tone = TONES[x["tone"]]
			if filters.get("rating") and tone != filters.rating:
				continue
			ref = x["ref"]
			rows.append(
				{
					"visit_date": c.visit_date,
					"consultation": c.name,
					"farmer_name": c.farmer_name,
					"village": c.village,
					"test_group": _(x["glabel"][0]),
					"parameter": _(ref["l"][0]),
					"value": x["value"],
					"unit": ref["u"],
					"result": x["en"],
					"tone": tone,
					"normal_range": ref["r"][0],
					"test_lab": c.test_lab,
					"test_sample_date": c.test_sample_date,
				}
			)
	return u.columns(COLUMNS), rows
