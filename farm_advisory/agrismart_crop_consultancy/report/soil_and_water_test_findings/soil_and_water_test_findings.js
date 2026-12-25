frappe.query_reports["Soil and Water Test Findings"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Visit Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -3),
		},
		{
			fieldname: "to_date",
			label: __("To Visit Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "village", label: __("Village"), fieldtype: "Link", options: "Farm Village" },
		{ fieldname: "branch", label: __("Branch"), fieldtype: "Link", options: "Branch" },
		{
			fieldname: "prescription_status",
			label: __("Prescription Status"),
			fieldtype: "Select",
			options: "\nDraft\nAgronomist Approved\nIssued to Farmer",
		},
		{
			fieldname: "test_group",
			label: __("Test"),
			fieldtype: "Select",
			options: "\nSoil\nWater",
		},
		{
			fieldname: "rating",
			label: __("Rating"),
			fieldtype: "Select",
			options: "\nNormal\nWatch\nAction",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		const c = {
			Normal: "--green-600",
			Watch: "--yellow-700",
			Action: "--red-600",
			Planned: "--blue-600",
			Done: "--green-600",
			Skipped: "--gray-600",
			High: "--red-600",
			Critical: "--red-600",
		}[data && data[column.fieldname]];
		if (c && ["tone", "status", "severity"].includes(column.fieldname)) {
			value = `<span style="color:var(${c});font-weight:600">${value}</span>`;
		}
		return value;
	},
};
