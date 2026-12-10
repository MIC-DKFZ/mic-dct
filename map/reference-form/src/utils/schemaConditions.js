// SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
// SPDX-License-Identifier: Apache-2.0

// Fields with "x-visible-if" in the MAP schema are shown, required and written to the profile only
// when a field next to them has a certain value, e.g. the custom license text only for "Custom / Other":
//   "x-visible-if": {"field": "license", "equals": "Custom / Other"}
//   "x-visible-if": {"field": "body_region", "includes": "Other"}      (list fields)
//   "x-visible-if": {"field": "duplicates_removed", "notEquals": "no"}
// JSON Schema validators ignore the keyword, so the schema stays valid.
export const isFieldVisible = (fieldSchema, siblings) => {
  const rule = fieldSchema?.["x-visible-if"];
  if (!rule) return true;
  const value = siblings?.[rule.field];
  if ("equals" in rule) return value === rule.equals;
  if ("includes" in rule) return Array.isArray(value) && value.includes(rule.includes);
  if ("notEquals" in rule) return value !== rule.notEquals;
  return true;
};
