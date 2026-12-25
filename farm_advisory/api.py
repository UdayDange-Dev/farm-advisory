"""Whitelisted endpoints used by the Spray Schedule and Basal Dose forms.

The previews run the *same* calculation as ``validate()`` on an unsaved copy
of the form, so the browser never computes a figure the server would not.
"""

import frappe
from frappe import _
from frappe.utils import flt

from farm_advisory.utils.basal_calc import apply_basal_calculation
from farm_advisory.utils.report import render_basal_html, render_spray_html
from farm_advisory.utils.share import (
	basal_csv,
	basal_whatsapp_text,
	consultation_whatsapp_text,
	parse_legacy_basal,
	spray_whatsapp_text,
)
from farm_advisory.utils.spray_calc import apply_spray_calculation

SPRAY_PARENT = (
	"area_sq_ft",
	"area_acre",
	"plant_count",
	"total_water",
	"tanks_required",
	"tank_loads",
	"crop_age",
	"crop_age_days",
	"bahar_age",
	"bahar_age_days",
	"grand_total",
	"grand_pack_total",
)
SPRAY_SPRAY = ("spray_no", "spray_total", "spray_pack_total")
SPRAY_PRODUCT = (
	"spray_no",
	"base_unit",
	"big_unit",
	"total_qty",
	"total_qty_big",
	"per_tank_qty",
	"pack_suggestion",
	"pack_total_qty",
	"amount",
	"pack_amount",
)
BASAL_PARENT = ("total_plants", "total_qty_kg", "grand_total")
BASAL_CROP = (
	"crop_no",
	"area",
	"area_sq_m",
	"area_acre",
	"crop_age",
	"plant_count",
	"dose_gm_per_plant",
	"total_qty_kg",
	"total_bags",
	"total_cost",
	"cost_per_plant",
)
BASAL_FERT = ("crop_no", "rate_gm", "qty_kg", "qty_basis", "bags", "cost_per_kg", "amount", "cost_per_plant")
CC_PARENT = (
	"land_r",
	"farmer_category",
	"crop_area_total",
	"landholder_area_total",
	"total_plants",
	"crop_summary",
	"problem_count",
	"max_severity",
	"ndvi_latest",
	"ndvi_change",
	"ndvi_status",
	"spray_decision",
	"irr_dripper_count",
	"irr_flow_lph",
	"irr_water_l",
	"irr_water_per_plant",
	"irr_depth_mm",
	"irr_status",
	"crop_block_count",
	"tests_normal",
	"tests_watch",
	"tests_action",
)
CC_BLOCK = ("block_no", "crop_stage", "age_mode", "plant_age", "area_acre", "plant_count", "plants_per_acre")
CC_PUMP = ("discharge_lpm",)
CC_PROBLEM = ("evidence_count",)
SHARE_DOCTYPES = ("Spray Schedule", "Basal Dose Recommendation", "Crop Consultation")


def _form_doc(doctype, doc):
	"""An unsaved Document built from the form, after a permission check."""
	data = frappe.parse_json(doc) if isinstance(doc, str) else doc
	if not isinstance(data, dict) or data.get("doctype") != doctype:
		frappe.throw(_("Invalid document"))
	name = data.get("name")
	if name and not data.get("__islocal") and frappe.db.exists(doctype, name):
		frappe.has_permission(doctype, "read", name, throw=True)
	else:
		frappe.has_permission(doctype, "create", throw=True)
	d = frappe.get_doc(data)
	d.farmer_name = " ".join(p for p in (d.first_name, d.middle_name, d.last_name) if p)
	if d.whatsapp_same_as_mobile:
		d.whatsapp_no = d.mobile_no
	return d


def _pick(obj, fields):
	return {f: obj.get(f) for f in fields}


def _rows(rows, fields):
	return {r.name: _pick(r, fields) for r in rows or [] if r.name}


@frappe.whitelist()
def preview_spray_schedule(doc: str | dict):
	d = _form_doc("Spray Schedule", doc)
	d.normalise_sprays(strict=False)
	for p in d.products or []:
		if p.product and not p.product_name:
			p.product_name, p.product_name_mr = frappe.db.get_value(
				"Spray Product", p.product, ["product_name", "product_name_mr"]
			) or (p.product, None)
	apply_spray_calculation(d)
	return {
		"parent": _pick(d, SPRAY_PARENT),
		"sprays": _rows(d.sprays, SPRAY_SPRAY),
		"products": _rows(d.products, SPRAY_PRODUCT),
		"html": render_spray_html(d),
	}


@frappe.whitelist()
def preview_basal_dose(doc: str | dict):
	d = _form_doc("Basal Dose Recommendation", doc)
	d.normalise_crops(strict=False)
	for f in d.fertilizers or []:
		if f.fertilizer and not f.fertilizer_name:
			f.fertilizer_name = frappe.db.get_value("Farm Fertilizer", f.fertilizer, "fertilizer_name")
	apply_basal_calculation(d)
	return {
		"parent": _pick(d, BASAL_PARENT),
		"crops": _rows(d.crops, BASAL_CROP),
		"fertilizers": _rows(d.fertilizers, BASAL_FERT),
		"purchase_items": [
			_pick(p, ("fertilizer_name", "pack_kg", "qty_kg", "amount")) for p in d.purchase_items
		],
		"html": render_basal_html(d),
	}


@frappe.whitelist()
def preview_crop_consultation(doc: str | dict):
	from farm_advisory.utils import consultation_calc as cc
	from farm_advisory.utils import test_ranges
	from farm_advisory.utils.i18n import lang_key

	d = _form_doc("Crop Consultation", doc)
	cc.apply_consultation_calculation(d)
	return {
		"parent": _pick(d, CC_PARENT),
		"crop_blocks": _rows(d.crop_blocks, CC_BLOCK),
		"pumps": _rows(d.pumps, CC_PUMP),
		"problems": _rows(d.problems, CC_PROBLEM),
		"panels": {
			"advisory_html": cc.advisory_html(d),
			"data_checks": cc.checks_html(d),
			"followup_plan": cc.followup_html(d),
			"ndvi_chart": cc.ndvi_svg(d),
			"obs_checklist": cc.checklist_html(d),
			**cc.test_panels(d),
		},
		"tests": test_ranges.results(d, lang_key(d.report_language)),
	}


@frappe.whitelist()
def get_test_reference(lang: str = "both"):
	"""Parameter, unit, normal range and source of every soil / water test row (no record data)."""
	from farm_advisory.utils import test_ranges

	frappe.has_permission("Crop Consultation", "read", throw=True)
	return test_ranges.reference(lang if lang in ("en", "mr", "both") else "both")


@frappe.whitelist()
def parse_satyukt_json(content: str):
	"""Field values and NDVI rows from a pasted Satyukt JSON (nothing is saved)."""
	from farm_advisory.utils.consultation_calc import parse_satyukt

	frappe.has_permission("Crop Consultation", "write", throw=True)
	if len(content or "") > 500_000:
		frappe.throw(_("The JSON is too large."))
	try:
		data = frappe.parse_json(content)
	except Exception:
		frappe.throw(_("Invalid JSON."))
	return parse_satyukt(data)


@frappe.whitelist()
def get_crop_defaults(crop: str):
	"""Default spacing and the basal fertilizer template for a crop.

	Mirrors ``rowFromTpl`` in the reference: a template override wins, else
	the fertilizer master's pack, contents and price are used.
	"""
	frappe.has_permission("Farm Crop", "read", crop, throw=True)
	c = frappe.get_doc("Farm Crop", crop)
	rows = []
	for t in c.fertilizer_template or []:
		f = (
			frappe.db.get_value(
				"Farm Fertilizer",
				t.fertilizer,
				["fertilizer_name", "pack_kg", "contains", "cost_per_bag"],
				as_dict=True,
			)
			or {}
		)
		rows.append(
			{
				"fertilizer": t.fertilizer,
				"fertilizer_name": f.get("fertilizer_name") or t.fertilizer,
				"pack_kg": flt(t.pack_kg) or flt(f.get("pack_kg")),
				"contains": t.contains or f.get("contains"),
				"cost_per_bag": flt(t.cost_per_bag) or flt(f.get("cost_per_bag")),
				"rate": flt(t.rate),
				"rate_unit": t.rate_unit or "gm / plant",
			}
		)
	return {
		"row_spacing": flt(c.default_row_spacing),
		"plant_spacing": flt(c.default_plant_spacing),
		"template": rows,
	}


@frappe.whitelist()
def get_first_spray_product(category: str):
	"""The prototype pre-selects the first product of a category."""
	frappe.has_permission("Spray Product", "read", throw=True)
	return frappe.db.get_value(
		"Spray Product",
		{"category": category, "is_active": 1},
		["name", "default_dose_unit"],
		order_by="creation asc, name asc",
		as_dict=True,
	)


@frappe.whitelist()
def get_whatsapp_message(doctype: str, name: str):
	"""WhatsApp / copy text of a record."""
	if doctype not in SHARE_DOCTYPES:
		frappe.throw(_("Not supported"))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	if not doc.farmer_name:
		frappe.throw(_("Enter the farmer's name before sharing."))
	if doctype == "Spray Schedule":
		text = spray_whatsapp_text(doc)
	elif doctype == "Crop Consultation":
		text = consultation_whatsapp_text(doc)
	else:
		text = basal_whatsapp_text(doc)
	return {"number": doc.whatsapp_target(), "text": text}


@frappe.whitelist()
def download_basal_csv(name: str):
	doc = frappe.get_doc("Basal Dose Recommendation", name)
	doc.check_permission("export")
	safe = "".join(ch if ch.isalnum() else "_" for ch in (doc.farmer_name or "Farmer"))
	frappe.response["type"] = "download"
	frappe.response["filename"] = f"basal-dose-{safe}.csv"
	frappe.response["filecontent"] = basal_csv(doc).encode("utf-8")
	frappe.response["content_type"] = "text/csv; charset=utf-8"


@frappe.whitelist()
def import_legacy_basal_file(content: str):
	"""Field values for a new Basal Dose Recommendation from an old calculator file."""
	frappe.has_permission("Basal Dose Recommendation", "create", throw=True)
	if len(content or "") > 2_000_000:
		frappe.throw(_("File is too large."))
	return parse_legacy_basal(content)


@frappe.whitelist()
def get_demo_consultation():
	"""v5 "Load demo data": field values for a NEW, unsaved Crop Consultation form.

	Writes nothing. The form fills itself and the user decides whether to save. Masters that
	this site does not have are left out, so the demo never creates or invents records.
	"""
	from frappe.utils import add_years, getdate, today

	frappe.has_permission("Crop Consultation", "create", throw=True)

	def known(doctype, name):
		return name if frappe.db.exists(doctype, name) else None

	district = known("Farm District", "Ahilyanagar") or known("Farm District", "Ahmednagar")
	crop = known("Farm Crop", "Pomegranate")
	planted = getdate(add_years(today(), -5)).replace(month=6, day=15)
	parent = {
		"first_name": "Rajesh",
		"last_name": "Patil",
		"mobile_no": "9000000000",
		"whatsapp_same_as_mobile": 1,
		"state": known("Farm State", "Maharashtra"),
		"district": district,
		"taluka": known("Farm Taluka", "Sangamner"),
		"latitude": 19.567,
		"longitude": 74.21,
		"gps_accuracy": 8,
		"consultant": "Demo Consultant",
		"farm_area_unit": "Acre",
		"total_area": 10,
		"irrigated_area": 7,
		"non_irrigated_area": 3,
		"dripper_lph": 4,
		"drip_area": 5,
		"filter_sand": 1,
		"filter_screen": 1,
		"soil_t_ph": 8.2, "soil_t_ec": 0.6, "soil_t_oc": 0.42, "soil_t_n": 250, "soil_t_p": 18,
		"soil_t_k": 320, "soil_t_zn": 0.5, "soil_t_fe": 3.8, "soil_t_caco3": 12,
		"water_ph": 7.9, "water_ec": 1.1, "water_tds": 700, "water_sar": 2.4, "water_rsc": 1.8,
		"water_bicarbonate": 320, "water_iron": 0.4, "water_hardness": 260,
		"next_visit": today(),
	}  # fmt: skip
	tables = {
		"crop_blocks": [
			{
				"crop": crop,
				"variety": known("Farm Crop Variety", "Pomegranate - Bhagwa") if crop else None,
				"crop_stage": "Fruit development",
				"irrigation_method": "Drip",
				"age_mode": "From planting date",
				"plantation_date": str(planted),
				"area": 3,
				"area_unit": "Acre",
				"row_spacing": 4.5,
				"plant_spacing": 2,
				"spacing_unit": "Metre",
			}
		],
		"water_sources": [{"source": "Borewell"}, {"source": "Farm pond"}],
		"pumps": [{"pump_hp": "7.5 HP", "discharge": 3.5, "discharge_unit": "LPS", "status": "Working"}],
		"problems": [
			{
				"block_no": 1,
				"problem_type": "Physiological disorder",
				"crop_stage": "Fruit development",
				"affected_part": "Fruit",
				"severity": "Medium",
				"affected_pct": 5,
				"observed_on": today(),
				"observation": "Fruit cracking after irregular irrigation",
			}
		],
		"prescription_items": [
			{
				"category": "Micronutrient",
				"product": "Multi micronutrient",
				"dose": 2,
				"dose_unit": "gm",
				"per": "1 L water",
				"method": "Spray",
				"timing": "Morning",
			}
		],
	}
	return {"parent": {k: v for k, v in parent.items() if v is not None}, "tables": tables}


@frappe.whitelist()
def get_consultation_spray_schedules(consultation: str):
	"""The visit's farmer's Spray Schedules (the user's Spray Schedule permissions apply)."""
	from farm_advisory.utils.consultation_outputs import spray_schedules

	doc = frappe.get_doc("Crop Consultation", consultation)
	doc.check_permission("read")
	if not frappe.has_permission("Spray Schedule", "read"):
		return {"allowed": False, "rows": []}
	return {
		"allowed": True,
		"can_create": bool(frappe.has_permission("Spray Schedule", "create")),
		"rows": spray_schedules(doc.customer),
	}
