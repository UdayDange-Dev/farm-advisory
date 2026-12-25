# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

"""Diagnosis cases across visits, with the evidence (photos / videos) behind each."""

import frappe
from frappe import _

from farm_advisory.agrismart_crop_consultancy.report import consultancy_report_utils as u

COLUMNS = [
	("visit_date", "Visit Date", "Date", None, 95),
	("consultation", "Consultation", "Link", "Crop Consultation", 140),
	("farmer_name", "Farmer", "Data", None, 160),
	("village", "Village", "Link", "Farm Village", 110),
	("case_no", "Case", "Int", None, 55),
	("block_no", "Block", "Int", None, 55),
	("crop", "Crop", "Link", "Farm Crop", 110),
	("problem_type", "Problem", "Data", None, 150),
	("crop_stage", "Stage", "Data", None, 110),
	("affected_part", "Part", "Data", None, 90),
	("severity", "Severity", "Data", None, 80),
	("affected_pct", "Affected %", "Percent", None, 85),
	("evidence_count", "Evidence", "Int", None, 75),
	("observation", "Observation", "Data", None, 220),
	("prescription_status", "Prescription Status", "Data", None, 140),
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
