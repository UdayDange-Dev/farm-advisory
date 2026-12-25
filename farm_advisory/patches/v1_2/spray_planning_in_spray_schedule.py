"""Spray planning moved to the Spray Schedule module: remove the retired standard records.

The Crop Consultation Spray Plan table and its rows stay in the database (nothing is erased);
the consultation form no longer shows or uses them.
"""

import frappe

RETIRED = (
	("Print Format", "Crop Consultation Spray Sheet"),
	("Report", "Spray Plan Register"),
	("Number Card", "Consultation Sprays Planned"),
)


def execute():
	for doctype, name in RETIRED:
		if frappe.db.exists(doctype, name):
			frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
