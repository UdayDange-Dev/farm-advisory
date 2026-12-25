"""Crop Consultation prescription workflow: Draft → Agronomist Approved → Issued to Farmer.

* Only the approver roles (Farm Agronomist, Farm Advisory Manager, System Manager) approve,
  issue or revert, and only through these actions. The status field cannot be typed or imported.
* Approval needs the evidence v5 asks for (decision D5): farmer name and mobile, a crop block,
  a diagnosis case backed by a photo / video or a soil / water test, and a product or note.
  An agronomist may approve a visit they created; who approved and when is always recorded.
* Once approved, the record is locked: only follow-ups, the next visit and the spray-plan
  status / done-on / remarks may change. Any other change needs "Revert to Draft" (with a
  reason, kept in the timeline) and a new approval.
"""

import re

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, get_datetime, get_fullname, getdate, now_datetime

DRAFT, APPROVED, ISSUED = "Draft", "Agronomist Approved", "Issued to Farmer"
APPROVER_ROLES = {"Farm Agronomist", "Farm Advisory Manager", "System Manager"}
LOCKED_STATUSES = (APPROVED, ISSUED)

# set only by the workflow actions
WORKFLOW_FIELDS = {"status", "agronomist", "approved_by", "approved_on", "issued_by", "issued_on"}
# may still change on an approved or issued record
OPEN_AFTER_APPROVAL = {"followups", "next_visit"}
NO_VALUE = ("Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Fold")


def is_approver(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or bool(APPROVER_ROLES & set(frappe.get_roles(user)))


def _require_approver(action):
	if not is_approver():
		frappe.throw(
			_("Only a Farm Agronomist or Farm Advisory Manager can {0} a prescription.").format(action),
			frappe.PermissionError,
			title=_("Not Allowed"),
		)


# --------------------------------------------------------------------------- #
# Approval gate (D5)
# --------------------------------------------------------------------------- #
def approval_gaps(doc):
	"""What is still missing before approval: ``[(en, mr)]``; empty when ready."""
	gaps = []
	if not (
		(doc.first_name or "").strip() and (doc.last_name or "").strip() and (doc.mobile_no or "").strip()
	):
		gaps.append(("Farmer first name, last name and mobile", "शेतकऱ्याचे नाव, आडनाव व मोबाईल"))
	if not any(b.crop for b in doc.get("crop_blocks") or []):
		gaps.append(("At least one crop block with a crop", "किमान एक पीक विभाग (पिकासह)"))
	has_case_evidence = any(cint(p.evidence_count) for p in doc.get("problems") or [])
	has_tests = cint(doc.tests_normal) + cint(doc.tests_watch) + cint(doc.tests_action) > 0
	if not (has_case_evidence or has_tests):
		gaps.append(
			(
				"Evidence: a diagnosis case with a linked photo / video, or soil / water test values",
				"पुरावा: फोटो / व्हिडिओ जोडलेले निदान प्रकरण, किंवा माती / पाणी चाचणी मूल्ये",
			)
		)
	if not (
		any((p.product or "").strip() for p in doc.get("prescription_items") or [])
		or (doc.agronomic_notes or "").strip()
	):
		gaps.append(
			("At least one product / fertilizer or an agronomic note", "किमान एक उत्पादन / खत किंवा कृषी टिप्पणी")
		)
	return gaps


# --------------------------------------------------------------------------- #
# Save-time rules (called from validate)
# --------------------------------------------------------------------------- #
def validate(doc):
	before = None if doc.is_new() else doc.get_doc_before_save()
	old_status = before.status if before else DRAFT
	doc.status = doc.status or DRAFT
	if not doc.flags.workflow_action and not frappe.flags.in_patch:
		if doc.status != old_status:
			frappe.throw(
				_(
					"The prescription status changes only through Approve, Issue to Farmer or Revert to Draft."
				),
				title=_("Use the Workflow Actions"),
			)
		if before:
			for f in WORKFLOW_FIELDS - {"status"}:
				if not _same(doc.meta.get_field(f), doc.get(f), before.get(f)):
					doc.set(f, before.get(f))  # read-only on the form; never taken from a request
		elif doc.status == DRAFT:
			for f in WORKFLOW_FIELDS - {"status", "agronomist"}:
				doc.set(f, None)
	if before and old_status in LOCKED_STATUSES and doc.status in LOCKED_STATUSES:
		changed = locked_changes(doc, before)
		if changed:
			frappe.throw(
				_(
					"This prescription is {0} and locked. Only follow-ups and the next visit can change. Changed: {1}. Ask an agronomist to Revert to Draft first."
				).format(_(old_status), ", ".join(changed)),
				title=_("Prescription Locked"),
			)


def locked_changes(doc, before):
	"""Labels of everything that differs from the saved record, outside the open fields."""
	changed = []
	for df in doc.meta.fields:
		f = df.fieldname
		if df.fieldtype in NO_VALUE or f in OPEN_AFTER_APPROVAL or f in WORKFLOW_FIELDS or df.read_only:
			continue
		if df.fieldtype in ("Table", "Table MultiSelect"):
			if _rows_differ(doc.get(f) or [], before.get(f) or [], set()):
				changed.append(_(df.label))
		elif not _same(df, doc.get(f), before.get(f)):
			changed.append(_(df.label))
	return changed


def _rows_differ(rows, old_rows, skip):
	if [r.name for r in rows] != [r.name for r in old_rows]:
		return True
	for r, o in zip(rows, old_rows, strict=True):
		for df in r.meta.fields:
			if df.fieldtype in NO_VALUE or df.read_only or df.fieldname in skip:
				continue
			if not _same(df, r.get(df.fieldname), o.get(df.fieldname)):
				return True
	return False


def _same(df, a, b):
	"""Equal as stored: blank ≈ 0 for numbers, dates compared as dates, 10 == 10.0."""
	t = df.fieldtype if df else "Data"
	if t in ("Int", "Float", "Currency", "Percent", "Check"):
		return flt(a) == flt(b)
	if a in (None, "") or b in (None, ""):
		return (a in (None, "")) == (b in (None, ""))
	if t == "Date":
		return getdate(a) == getdate(b)
	if t == "Datetime":
		return get_datetime(a) == get_datetime(b)
	return cstr(a) == cstr(b)


# --------------------------------------------------------------------------- #
# Actions
# --------------------------------------------------------------------------- #
def _transition(doc, status, values, comment):
	doc.flags.workflow_action = True
	doc.status = status
	doc.update(values)
	doc.save()
	doc.add_comment("Info", comment)
	return doc


def _load_workflow_state(doc):
	"""Status and approval fields as saved: never taken from the request body."""
	if doc.is_new() or not frappe.db.exists(doc.doctype, doc.name):
		doc.update({f: None for f in WORKFLOW_FIELDS - {"agronomist"}})
		doc.status = DRAFT
		return
	doc.update(frappe.db.get_value(doc.doctype, doc.name, sorted(WORKFLOW_FIELDS), as_dict=True))
	doc.status = doc.status or DRAFT


def approve(doc):
	_require_approver(_("approve"))
	doc.check_permission("write")
	_load_workflow_state(doc)
	if doc.status != DRAFT:
		frappe.throw(_("Only a Draft prescription can be approved (this one is {0}).").format(_(doc.status)))
	gaps = approval_gaps(doc)
	if gaps:
		frappe.throw(
			_("Complete these before approval:")
			+ "<ul>"
			+ "".join(f"<li>{_(en)}</li>" for en, _mr in gaps)
			+ "</ul>",
			title=_("Not Ready for Approval"),
		)
	user = frappe.session.user
	return _transition(
		doc,
		APPROVED,
		{"approved_by": user, "approved_on": now_datetime(), "agronomist": get_fullname(user)},
		_("Prescription approved by {0}.").format(get_fullname(user)),
	)


def issue(doc):
	_require_approver(_("issue"))
	doc.check_permission("write")
	_load_workflow_state(doc)
	if doc.status != APPROVED:
		frappe.throw(_("Only an approved prescription can be issued to the farmer."))
	user = frappe.session.user
	return _transition(
		doc,
		ISSUED,
		{"issued_by": user, "issued_on": now_datetime()},
		_("Prescription issued to the farmer by {0}.").format(get_fullname(user)),
	)


def revert(doc, reason):
	_require_approver(_("revert"))
	doc.check_permission("write")
	_load_workflow_state(doc)
	reason = (reason or "").strip()
	if doc.status not in LOCKED_STATUSES:
		frappe.throw(_("The prescription is already a Draft."))
	if not reason:
		frappe.throw(_("Give the reason for reverting to Draft."), title=_("Reason Required"))
	was = doc.status
	return _transition(
		doc,
		DRAFT,
		{"approved_by": None, "approved_on": None, "issued_by": None, "issued_on": None},
		_("Reverted from {0} to Draft by {1}. Reason: {2}").format(
			_(was), get_fullname(frappe.session.user), frappe.utils.escape_html(reason)
		),
	)


# --------------------------------------------------------------------------- #
# Spray Schedule (the spray planner): a new one filled in from a visit
# --------------------------------------------------------------------------- #
FARMER_FIELDS = (
	"customer", "first_name", "middle_name", "last_name", "village", "taluka", "district", "state",
	"pin_code", "mobile_no", "whatsapp_same_as_mobile", "whatsapp_no", "email_id", "customer_address",
	"address_display", "branch", "report_language",
)  # fmt: skip
BLOCK_FIELDS = (
	"crop",
	"variety",
	"plantation_date",
	"bahar",
	"area",
	"area_unit",
	"row_spacing",
	"plant_spacing",
	"spacing_unit",
)
PER_LITRE = re.compile(r"^\s*(1\s*)?(l|lt|ltr|lit|litre|liter|litres|liters|लि)\b", re.I)
DOSE_PER_LITRE = {"ml": "ml / L", "gm": "gm / L"}


def spray_product(name):
	"""The active Spray Product master for a prescribed product name (named by product name)."""
	name = (name or "").strip()
	if not name:
		return None
	return frappe.db.get_value(
		"Spray Product",
		{"name": name, "is_active": 1},
		["name", "category", "default_dose_unit"],
		as_dict=True,
	)


def make_spray_schedule(source_name, block_no=1):
	"""A new, unsaved Spray Schedule from a visit: farmer, one crop block, the visit link and the
	prescribed products found in the Spray Product master (one spray on the next-visit date).

	A dose is carried only when it is per litre of water (Spray Schedule doses are per litre);
	other products are listed for the user to pick in the Spray Schedule.
	"""
	src = frappe.get_doc("Crop Consultation", source_name)
	src.check_permission("read")
	frappe.has_permission("Spray Schedule", "create", throw=True)
	blocks = src.get("crop_blocks") or []
	block = next((b for b in blocks if cint(b.block_no) == cint(block_no)), blocks[0] if blocks else None)
	target = frappe.new_doc("Spray Schedule")
	for f in FARMER_FIELDS:
		target.set(f, src.get(f))
	target.crop_consultation = src.name
	if block:
		for f in BLOCK_FIELDS:
			target.set(f, block.get(f))
		if cint(block.plants_manual):
			target.plant_count, target.plants_manual = block.plant_count, 1
	not_found = []
	products = []
	for p in src.get("prescription_items") or []:
		if not (p.product or "").strip():
			continue
		master = spray_product(p.product)
		if not master or not master.category:
			not_found.append(p.product.strip())
			continue
		row = {"spray_no": 1, "product": master.name, "category": master.category}
		if flt(p.dose) and p.dose_unit in DOSE_PER_LITRE and PER_LITRE.match(p.per or ""):
			row.update(dose=flt(p.dose), dose_unit=DOSE_PER_LITRE[p.dose_unit])
		elif master.default_dose_unit:
			row["dose_unit"] = master.default_dose_unit
		products.append(row)
	if products:
		target.append("sprays", {"spray_no": 1, "spray_date": src.next_visit})
		for row in products:
			target.append("products", row)
	if not_found:
		frappe.msgprint(
			_(
				"Not in the Spray Product list, so not filled in: {0}. Pick them in the Spray Schedule."
			).format(", ".join(frappe.utils.escape_html(x) for x in not_found)),
			title=_("Products to Add"),
			indicator="orange",
		)
	return target
