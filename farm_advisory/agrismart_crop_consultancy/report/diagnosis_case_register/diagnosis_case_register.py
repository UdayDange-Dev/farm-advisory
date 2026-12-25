# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""Diagnosis cases across visits, with the evidence (photos / videos) behind each."""

import frappe
from frappe import _

from farm_advisory.agrismart_crop_consultancy.report import consultancy_report_utils as u

COLUMNS = [
	("visit_date", _("Visit Date"), "Date", None, 95),
	("consultation", _("Consultation"), "Link", "Crop Consultation", 140),
	("farmer_name", _("Farmer"), "Data", None, 160),
	("village", _("Village"), "Link", "Farm Village", 110),
	("case_no", _("Case"), "Int", None, 55),
	("block_no", _("Block"), "Int", None, 55),
	("crop", _("Crop"), "Link", "Farm Crop", 110),
	("problem_type", _("Problem"), "Data", None, 150),
	("crop_stage", _("Stage"), "Data", None, 110),
	("affected_part", _("Part"), "Data", None, 90),
	("severity", _("Severity"), "Data", None, 80),
	("affected_pct", _("Affected %"), "Percent", None, 85),
	("evidence_count", _("Evidence"), "Int", None, 75),
	("observation", _("Observation"), "Data", None, 220),
	("prescription_status", _("Prescription Status"), "Data", None, 140),
]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	parents = u.consultations(filters)
	cond = {}
	for key in ("problem_type", "severity"):
		if filters.get(key):
			cond[key] = filters[key]
	rows = u.child_rows(
		"Crop Consultation Problem",
		parents,
		[
			"block_no",
			"problem_type",
			"crop_stage",
			"affected_part",
			"severity",
			"affected_pct",
			"evidence_count",
			"observation",
		],
		cond,
	)
	crops = u.block_crops([r["consultation"] for r in rows])
	out = []
	for r in rows:
		r["case_no"] = r["idx"]
		r["crop"] = crops.get((r["consultation"], r.get("block_no") or 1))
		r["prescription_status"] = r.pop("parent_status")
		if filters.get("crop") and r["crop"] != filters.crop:
			continue
		if filters.get("without_evidence") and r.get("evidence_count"):
			continue
		out.append(r)
	out.sort(key=lambda r: (str(r.get("visit_date") or ""), r["consultation"], r["idx"]), reverse=True)
	return u.columns(COLUMNS), out
