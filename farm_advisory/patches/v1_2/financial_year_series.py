"""Number Crop Consultation, Spray Schedule and Basal Dose by financial year.

The new series comes with the DocTypes. A site whose Document Naming Settings
still hold the old calendar-year series (saved as Property Setters) is moved to
the financial-year one; a series someone changed to anything else is kept.
Existing records keep their names.
"""

import frappe

from farm_advisory.utils.naming import OLD_SERIES, SERIES


def execute():
	for doctype, new in SERIES.items():
		for prop in ("options", "default"):
			for name in frappe.get_all(
				"Property Setter",
				filters={
					"doc_type": doctype,
					"field_name": "naming_series",
					"property": prop,
					"value": OLD_SERIES[doctype],
				},
				pluck="name",
			):
				frappe.db.set_value("Property Setter", name, "value", new, update_modified=False)
		frappe.clear_cache(doctype=doctype)
