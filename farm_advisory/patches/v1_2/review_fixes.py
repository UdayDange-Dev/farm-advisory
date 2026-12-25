# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""Fixes from the v5 code review.

* Photo / video rows saved without a capture time get their upload time, so that the save
  no longer fills it in (which made approved records look edited and blocked them).
* The Crop Consultation Spray Plan table is removed: sprays are planned in Spray Schedule.
"""

import frappe

SPRAY_PLAN = "Crop Consultation Spray Plan"


def execute():
	photo = frappe.qb.DocType("Crop Consultation Photo")
	(
		frappe.qb.update(photo)
		.set(photo.captured_on, photo.creation)
		.where(photo.captured_on.isnull())
		.where(photo.parenttype == "Crop Consultation")
	).run()

	if frappe.db.exists("DocType", SPRAY_PLAN):
		frappe.delete_doc("DocType", SPRAY_PLAN, force=True, ignore_permissions=True)
	frappe.db.sql_ddl("drop table if exists `tabCrop Consultation Spray Plan`")
