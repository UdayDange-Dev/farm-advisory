# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""Work out the farmer category (client rule, by total farm area) on saved consultations.

Only fills records whose category was not set by hand; modified dates are kept.
"""

import frappe
from frappe.utils import cint

from farm_advisory.utils import measure
from farm_advisory.utils.farmer import farmer_category_by_r


def execute():
	for row in frappe.get_all(
		"Crop Consultation",
		fields=["name", "total_area", "farm_area_unit", "farmer_category", "farmer_category_manual"],
	):
		land_r = measure.convert_area(row.total_area, row.farm_area_unit or "Acre", "Hectare") * 100
		values = {"land_r": land_r}
		if not cint(row.farmer_category_manual):
			values["farmer_category"] = farmer_category_by_r(land_r)
		frappe.db.set_value("Crop Consultation", row.name, values, update_modified=False)
