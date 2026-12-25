# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""Shared by the Crop Consultancy reports: permitted visits first, then their child rows."""

import frappe
from frappe import _

PARENT_FIELDS = ["name", "visit_date", "farmer_name", "mobile_no", "village", "status"]


def consultations(filters, extra_fields=()):
	"""Crop Consultations the user may read (``frappe.get_list`` applies permissions), by filters."""
	cond = {}
	if filters.get("from_date") and filters.get("to_date"):
		cond["visit_date"] = ["between", (filters.from_date, filters.to_date)]
	for key in ("customer", "village", "district", "branch"):
		if filters.get(key):
			cond[key] = filters[key]
	if filters.get("prescription_status"):
		cond["status"] = filters.prescription_status
	return frappe.get_list(
		"Crop Consultation",
		filters=cond,
		fields=PARENT_FIELDS + list(extra_fields),
		order_by="visit_date desc, creation desc",
		limit_page_length=0,
	)


def child_rows(child, parents, fields, cond=None):
	"""Rows of ``child`` belonging to ``parents`` only, each carrying its visit's columns."""
	if not parents:
		return []
	by_name = {p.name: p for p in parents}
	rows = frappe.get_all(
		child,
		filters={**(cond or {}), "parenttype": "Crop Consultation", "parent": ["in", list(by_name)]},
		fields=["parent", "idx", *fields],
		order_by="parent, idx",
		limit_page_length=0,
	)
	out = []
	for r in rows:
		p = by_name[r.pop("parent")]
		out.append(
			{
				**r,
				"consultation": p.name,
				"visit_date": p.visit_date,
				"farmer_name": p.farmer_name,
				"mobile_no": p.mobile_no,
				"village": p.village,
				"parent_status": p.status,
			}
		)
	return out


def block_crops(names):
	"""``{(consultation, block_no): crop}``."""
	if not names:
		return {}
	rows = frappe.get_all(
		"Crop Consultation Block",
		filters={"parenttype": "Crop Consultation", "parent": ["in", list(set(names))]},
		fields=["parent", "block_no", "crop"],
		limit_page_length=0,
	)
	return {(r.parent, r.block_no): r.crop for r in rows}


def columns(spec):
	return [
		{"fieldname": f, "label": _(l), "fieldtype": t, "options": o, "width": w} for f, l, t, o, w in spec
	]
