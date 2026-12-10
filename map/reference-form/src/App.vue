<!-- SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors. -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

<script setup>
import { computed, nextTick, onMounted, ref } from "vue";
import SchemaField from "./components/SchemaField.vue";
import { useFileDrop } from "./composables/useFileDrop";
import { isFieldVisible } from "./utils/schemaConditions";

const schema = ref(null);
const formData = ref({});
const errorMessage = ref("");
const validationMessage = ref("");
const validationErrors = ref({});
const isLoading = ref(false);
const validationBanner = ref(null);
const importInput = ref(null);
const importMessage = ref("");
// A file that cannot be loaded (wrong type, not a profile) is reported as an error (red note).
const importError = ref("");
// Name of the loaded profile file, shown with a "Remove" button.
const loadedProfileName = ref("");

const metadataSchemaUrl = computed(() => "/map-schema.json");

const createDefaultValue = (fieldSchema) => {
  if (!fieldSchema || typeof fieldSchema !== "object") return "";

  if (fieldSchema.default !== undefined) {
    return typeof fieldSchema.default === "object"
      ? JSON.parse(JSON.stringify(fieldSchema.default))
      : fieldSchema.default;
  }

  if (fieldSchema.type === "object") {
    return Object.fromEntries(
      Object.entries(fieldSchema.properties ?? {}).map(([key, childSchema]) => [key, createDefaultValue(childSchema)])
    );
  }

  if (fieldSchema.type === "array") {
    return [];
  }

  if (fieldSchema.type === "integer" || fieldSchema.type === "number") {
    return null;
  }

  return "";
};

const pruneSubmittedValue = (value, fieldSchema) => {
  if (!fieldSchema) return value;

  if (fieldSchema.type === "object") {
    // Hidden fields (x-visible-if) are left out, e.g. a custom license text after switching to CC BY.
    const nextObject = Object.fromEntries(
      Object.entries(fieldSchema.properties ?? {})
        .filter(([, childSchema]) => isFieldVisible(childSchema, value))
        .map(([key, childSchema]) => [key, pruneSubmittedValue(value?.[key], childSchema)])
        .filter(([, childValue]) => childValue !== undefined)
    );

    return Object.keys(nextObject).length ? nextObject : undefined;
  }

  if (fieldSchema.type === "array") {
    const nextArray = (Array.isArray(value) ? value : [])
      .map((item) => pruneSubmittedValue(item, fieldSchema.items))
      .filter((item) => {
        if (item === undefined) return false;
        if (typeof item === "string") return item.trim().length > 0;
        if (Array.isArray(item)) return item.length > 0;
        if (item && typeof item === "object") return Object.keys(item).length > 0;
        return true;
      });

    return nextArray.length ? nextArray : undefined;
  }

  if (fieldSchema.type === "integer" || fieldSchema.type === "number") {
    return value === "" || value === null || Number.isNaN(value) ? undefined : value;
  }

  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed ? trimmed : undefined;
  }

  return value;
};

const isMissingValue = (value, fieldSchema) => {
  if (fieldSchema?.type === "array") {
    return !Array.isArray(value) || value.length === 0;
  }

  if (fieldSchema?.type === "object") {
    return !value || typeof value !== "object";
  }

  if (fieldSchema?.type === "integer" || fieldSchema?.type === "number") {
    return value === null || value === "" || Number.isNaN(value);
  }

  if (typeof value === "string") {
    return value.trim().length === 0;
  }

  return value === null || value === undefined;
};

const getFieldLabel = (fieldSchema, fallback) => fieldSchema?.title || fallback || "This field";

const validateAgainstSchema = (value, fieldSchema, path, fallbackLabel = "") => {
  const errors = {};
  if (!fieldSchema) return errors;

  if (fieldSchema.type === "object") {
    const requiredFields = fieldSchema.required ?? [];

    requiredFields.forEach((key) => {
      const childSchema = fieldSchema.properties?.[key];
      const childValue = value?.[key];
      if (isFieldVisible(childSchema, value) && isMissingValue(childValue, childSchema)) {
        errors[`${path}.${key}`] = `${getFieldLabel(childSchema, key)} is required.`;
      }
    });

    // Hidden fields are not checked: they are not shown and not written to the profile.
    Object.entries(fieldSchema.properties ?? {}).forEach(([key, childSchema]) => {
      if (!isFieldVisible(childSchema, value)) return;
      Object.assign(
        errors,
        validateAgainstSchema(value?.[key], childSchema, `${path}.${key}`, key)
      );
    });

    if (
      fieldSchema.properties?.license &&
      fieldSchema.properties?.license_other &&
      value?.license === "Custom / Other" &&
      isMissingValue(value?.license_other, fieldSchema.properties.license_other)
    ) {
      errors[`${path}.license_other`] = 'Custom license / terms of use is required when "Custom / Other" is selected.';
    }

    // "Other" in a list of options needs the free-text field that names it. Checked structurally
    // (by which fields this object has) so it applies wherever modality/body_region appear, including
    // inside each repeatable composition entry.
    [
      ["modality", "Other modality"],
      ["body_region", "Other body region"],
    ].forEach(([key, label]) => {
      if (!fieldSchema.properties?.[key] || !fieldSchema.properties?.[`${key}_other`]) return;
      if (value?.[key]?.includes?.("Other") && isMissingValue(value?.[`${key}_other`], fieldSchema.properties?.[`${key}_other`])) {
        errors[`${path}.${key}_other`] = `${label} is required when "Other" is selected.`;
      }
    });

    // A composition entry's item count only means something together with its unit: once a count is
    // entered, the unit becomes required too (an entry with only a subject count needs no unit at all).
    if (
      fieldSchema.properties?.item_count &&
      fieldSchema.properties?.item_count_unit &&
      !isMissingValue(value?.item_count, fieldSchema.properties.item_count) &&
      isMissingValue(value?.item_count_unit, fieldSchema.properties.item_count_unit)
    ) {
      errors[`${path}.item_count_unit`] = "Item count unit is required when a number of items is entered.";
    }

    // An identifier and its scheme only mean something together: an identifier with no scheme is
    // ambiguous, and a scheme with no identifier names a kind of value that was never given.
    if (fieldSchema.properties?.name_identifier && fieldSchema.properties?.name_identifier_scheme) {
      const hasIdentifier = !isMissingValue(value?.name_identifier, fieldSchema.properties.name_identifier);
      const hasScheme = !isMissingValue(value?.name_identifier_scheme, fieldSchema.properties.name_identifier_scheme);
      if (hasIdentifier && !hasScheme) {
        errors[`${path}.name_identifier_scheme`] = "Identifier scheme is required when a name identifier is entered.";
      } else if (hasScheme && !hasIdentifier) {
        errors[`${path}.name_identifier`] = "Name identifier is required when an identifier scheme is selected.";
      }
    }

    // The answer to "Does this build on other datasets?" has to agree with the Source datasets list:
    // "reused" needs at least one source, "none" means the list must stay empty.
    if (fieldSchema.properties?.basic_information?.properties?.reuse_status && fieldSchema.properties?.source_datasets) {
      const status = value?.basic_information?.reuse_status;
      const filledSources = (Array.isArray(value?.source_datasets) ? value.source_datasets : []).filter(
        (item) => pruneSubmittedValue(item, fieldSchema.properties.source_datasets.items) !== undefined
      ).length;
      if (status === "reused" && filledSources === 0) {
        errors[`${path}.source_datasets`] = 'Add at least one source dataset, or change the answer to "none" or "unknown".';
      } else if (status === "none" && filledSources > 0) {
        errors[`${path}.source_datasets`] = 'Remove the source datasets, or change the answer to "reused".';
      }
    }

    // "anyOf" with "required" groups means an entry needs at least one of several fields, e.g. a source
    // dataset needs a name or an identifier (or both), a processing step a label or a description.
    if (Array.isArray(fieldSchema.anyOf) && fieldSchema.anyOf.every((option) => Array.isArray(option.required))) {
      const satisfied = fieldSchema.anyOf.some((option) =>
        option.required.every((key) => !isMissingValue(value?.[key], fieldSchema.properties?.[key]))
      );
      if (!satisfied) {
        const labels = fieldSchema.anyOf.map((option) =>
          option.required.map((key) => getFieldLabel(fieldSchema.properties?.[key], key)).join(" + ")
        );
        errors[`${path}.${fieldSchema.anyOf[0].required[0]}`] = `Fill in at least one of: ${labels.join(" or ")}.`;
      }
    }

    return errors;
  }

  if (fieldSchema.type === "array") {
    const entries = Array.isArray(value) ? value : [];

    const filledEntries = entries.filter((item) => pruneSubmittedValue(item, fieldSchema.items) !== undefined);
    if (fieldSchema.minItems && filledEntries.length < fieldSchema.minItems) {
      errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} needs at least ${fieldSchema.minItems} filled-in entr${
        fieldSchema.minItems === 1 ? "y" : "ies"
      } (${filledEntries.length} so far).`;
    }

    entries.forEach((item, index) => {
      Object.assign(
        errors,
        validateAgainstSchema(item, fieldSchema.items, `${path}.${index}`, `${fallbackLabel} ${index + 1}`)
      );
    });

    return errors;
  }

  if (isMissingValue(value, fieldSchema)) {
    return errors;
  }

  if (fieldSchema.enum?.length && !fieldSchema.enum.includes(value)) {
    errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must match one of the allowed options.`;
  }

  if (fieldSchema.type === "integer") {
    if (!Number.isInteger(value)) {
      errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must be a whole number.`;
    } else if (fieldSchema.minimum !== undefined && value < fieldSchema.minimum) {
      errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must be at least ${fieldSchema.minimum}.`;
    }
  }

  if (fieldSchema.type === "number") {
    if (typeof value !== "number" || Number.isNaN(value)) {
      errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must be a valid number.`;
    } else if (fieldSchema.minimum !== undefined && value < fieldSchema.minimum) {
      errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must be at least ${fieldSchema.minimum}.`;
    }
  }

  if (fieldSchema.format === "date" && typeof value === "string") {
    const date = new Date(`${value}T00:00:00Z`);
    // The format and a real calendar day (e.g. not 2024-13-45, which a loaded file could contain).
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
      errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must be a valid date in the format YYYY-MM-DD.`;
    }
  }

  // Identifiers, versions, references and lists of datasets may legitimately be only digits (e.g. a
  // Zenodo record ID). For an entry of a list, the list's name counts.
  const segments = path.split(".");
  let fieldName = segments.pop();
  if (/^\d+$/.test(fieldName)) fieldName = segments.pop() ?? "";
  if (
    fieldSchema.type === "string" &&
    !fieldSchema.enum?.length &&
    fieldSchema.format !== "date" &&
    !/identifier|version|reference|datasets/i.test(fieldName) &&
    typeof value === "string" &&
    /^\d+$/.test(value.trim())
  ) {
    errors[path] = `${getFieldLabel(fieldSchema, fallbackLabel)} must contain text and cannot be only digits.`;
  }

  return errors;
};

const loadSchema = async () => {
  isLoading.value = true;
  errorMessage.value = "";
  validationMessage.value = "";
  validationErrors.value = {};

  try {
    const response = await fetch(metadataSchemaUrl.value);
    if (!response.ok) {
      throw new Error("The metadata schema could not be loaded.");
    }

    const payload = await response.json();
    schema.value = payload;
    formData.value = createDefaultValue(payload);
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : "The metadata schema could not be loaded.";
    schema.value = null;
    formData.value = {};
  } finally {
    isLoading.value = false;
  }
};

// Checked on every change; the profile exists only while the form is valid.
const liveErrors = computed(() =>
  schema.value ? validateAgainstSchema(formData.value, schema.value, "metadata_profile") : {}
);
const liveErrorCount = computed(() => Object.keys(liveErrors.value).length);

const profile = computed(() => {
  if (!schema.value || liveErrorCount.value) return null;
  // The schema address and version first, so a saved profile says which form it follows.
  return {
    ...(schema.value.$id ? { $schema: schema.value.$id } : {}),
    ...(schema.value.version ? { map_version: schema.value.version } : {}),
    ...(pruneSubmittedValue(formData.value, schema.value) ?? {}),
  };
});

// Highlights what is still missing (the button, or Enter in a field).
const handleSubmit = async () => {
  if (!schema.value) return;

  validationErrors.value = liveErrors.value;
  const errorCount = liveErrorCount.value;
  if (!errorCount) {
    validationMessage.value = "";
    return;
  }

  validationMessage.value = `Please complete or correct the ${errorCount === 1 ? "highlighted field" : `${errorCount} highlighted fields`}. The profile appears as soon as the form is complete.`;
  // Move focus to the message, so keyboard and screen reader users notice it.
  await nextTick();
  validationBanner.value?.focus();
};

// Fills the form from a saved profile; only fields of the schema are taken over.
let skippedOnImport = 0;
const mergeIntoSchema = (fieldSchema, defaults, imported) => {
  if (imported === undefined || imported === null) return defaults;
  if (fieldSchema?.type === "object") {
    if (typeof imported !== "object" || Array.isArray(imported)) return defaults;
    return Object.fromEntries(
      Object.entries(fieldSchema.properties ?? {}).map(([key, childSchema]) => [
        key,
        mergeIntoSchema(childSchema, defaults?.[key], imported[key]),
      ])
    );
  }
  if (fieldSchema?.type === "array") {
    if (!Array.isArray(imported)) return defaults;
    return imported.map((item) => mergeIntoSchema(fieldSchema.items, createDefaultValue(fieldSchema.items), item));
  }
  if (fieldSchema?.type === "integer" || fieldSchema?.type === "number") {
    if (typeof imported === "number") return imported;
    if (typeof imported === "string" && imported.trim() !== "" && Number.isFinite(Number(imported))) return Number(imported);
    skippedOnImport += 1;
    return defaults;
  }
  if (typeof imported === "string") return imported;
  if (typeof imported === "number" && Number.isFinite(imported)) return String(imported);
  skippedOnImport += 1;
  return defaults;
};

// Recursively lists dotted paths present in an imported file but not declared anywhere in the
// schema, so an import can warn about data it is about to discard instead of dropping it silently
// (mergeIntoSchema above only ever reads keys the schema declares, so anything else is otherwise lost
// with no trace, including a profile's own map_version if it differs from the loaded schema's).
const findUnknownKeys = (fieldSchema, imported, path) => {
  if (imported === undefined || imported === null || typeof imported !== "object") return [];

  if (fieldSchema?.type === "object" && !Array.isArray(imported)) {
    const knownKeys = new Set(Object.keys(fieldSchema.properties ?? {}));
    const ownUnknown = Object.keys(imported)
      .filter((key) => !knownKeys.has(key))
      .map((key) => (path ? `${path}.${key}` : key));
    const nestedUnknown = Object.entries(fieldSchema.properties ?? {}).flatMap(([key, childSchema]) =>
      findUnknownKeys(childSchema, imported[key], path ? `${path}.${key}` : key)
    );
    return [...ownUnknown, ...nestedUnknown];
  }

  if (fieldSchema?.type === "array" && Array.isArray(imported)) {
    return imported.flatMap((item, index) => findUnknownKeys(fieldSchema.items, item, `${path}[${index}]`));
  }

  return [];
};

const loadProfileFile = async (file) => {
  if (!schema.value) return;
  // Cleared first, so the same message (e.g. loading the same file twice) is announced again.
  importMessage.value = "";
  importError.value = "";
  await nextTick();
  // Only JSON files, as in the file dialog (which offers only these).
  if (!file.name.toLowerCase().endsWith(".json")) {
    importError.value = `${file.name} is not a JSON file. Please choose a metadata profile saved from this page.`;
    return;
  }
  let imported;
  try {
    imported = JSON.parse(await file.text());
  } catch {
    importError.value = `${file.name} could not be read as JSON. Please choose a metadata profile saved from this page.`;
    return;
  }
  // A profile has at least one of the form's sections (basic_information, source_datasets, …).
  const sections = Object.keys(schema.value.properties ?? {});
  if (!imported || typeof imported !== "object" || Array.isArray(imported) || !sections.some((key) => key in imported)) {
    importError.value = `${file.name} is a JSON file, but not a metadata profile. Please choose a profile saved from this page.`;
    return;
  }
  try {
    skippedOnImport = 0;

    const importedVersion = typeof imported.map_version === "string" ? imported.map_version : null;
    const currentVersion = typeof schema.value.version === "string" ? schema.value.version : null;
    // map_version and $schema are handled separately (profile re-stamps them from the loaded schema
    // on export), so they are expected top-level keys and not reported as unknown.
    const unknownKeys = findUnknownKeys(schema.value, imported, "").filter(
      (key) => key !== "map_version" && key !== "$schema"
    );

    formData.value = mergeIntoSchema(schema.value, createDefaultValue(schema.value), imported);
    validationErrors.value = {};
    validationMessage.value = "";

    const notices = [];
    if (importedVersion && currentVersion && importedVersion !== currentVersion) {
      notices.push(
        `This profile was saved with MAP version ${importedVersion}, but this form uses version ${currentVersion}. Compatibility is not guaranteed, and saving again will relabel it as version ${currentVersion}.`
      );
    }
    if (unknownKeys.length) {
      const shown = unknownKeys.slice(0, 5).join(", ");
      const more = unknownKeys.length > 5 ? `, and ${unknownKeys.length - 5} more` : "";
      notices.push(
        `${unknownKeys.length} field${unknownKeys.length === 1 ? "" : "s"} in this file (${shown}${more}) ${
          unknownKeys.length === 1 ? "is" : "are"
        } not part of this schema and will be lost if you save.`
      );
    }
    if (skippedOnImport) {
      notices.push(
        `${skippedOnImport} ${skippedOnImport === 1 ? "value was" : "values were"} not of the expected type and left empty.`
      );
    }

    loadedProfileName.value = file.name;
    importMessage.value = `Loaded ${file.name}.${notices.length ? ` ${notices.join(" ")}` : ""} Please check the fields. The profile appears as soon as the form is complete.`;
  } catch {
    importError.value = `${file.name} could not be loaded. Please choose a metadata profile saved from this page.`;
  }
};

// Empties the form again, as if the page had just been opened.
const removeProfile = () => {
  formData.value = createDefaultValue(schema.value);
  validationErrors.value = {};
  validationMessage.value = "";
  loadedProfileName.value = "";
  importError.value = "";
  importMessage.value = "Profile removed. The form is empty again.";
};

const importProfile = (event) => {
  const file = event.target.files?.[0];
  // Reset, so choosing the same file again is noticed.
  event.target.value = "";
  if (file) loadProfileFile(file);
};

// Drag and drop onto the load area: one file, the same checks as the file dialog.
const { isDragging, dropHandlers } = useFileDrop({
  canDrop: () => Boolean(schema.value),
  onFile: loadProfileFile,
  onTooMany: () => {
    importMessage.value = "";
    importError.value = "Please drop one profile at a time.";
  },
});

// File name from the dataset title or identifier, e.g. "map-my-dataset-v2.json".
const profileFileName = computed(() => {
  const info = profile.value?.basic_information ?? {};
  const slug = String(info.title || info.identifier || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60);
  return slug ? `map-${slug}.json` : "metadata-profile.json";
});

const downloadProfile = () => {
  if (!profile.value) return;

  const blob = new Blob([`${JSON.stringify(profile.value, null, 2)}\n`], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = profileFileName.value;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

const updateFormData = (nextValue) => {
  formData.value = nextValue;
  if (validationMessage.value) {
    validationErrors.value = validateAgainstSchema(nextValue, schema.value, "metadata_profile");
    if (!Object.keys(validationErrors.value).length) {
      validationMessage.value = "";
    }
  }
};

onMounted(loadSchema);
</script>

<template>
  <div class="page">
    <header class="page-header">
      <h1>MAP (Metadata for Aggregation and Provenance)</h1>
      <p class="page-header__copy">
        Reference form for the MAP (Metadata for Aggregation and Provenance) JSON Schema. It
        documents where a republished, aggregated, or re-released dataset comes from: which source
        datasets it reuses, how they overlap, whether duplicates were removed, and how the data was
        processed. Fill in the form below. As soon as all required fields are complete, the profile
        appears next to it as a JSON file you can download and publish with your dataset. To update
        a saved profile, load it into the form.
      </p>
    </header>

    <main class="layout">
      <section class="form-area" aria-label="Metadata profile questionnaire">
        <div class="panel-header">
          <p class="panel-label">Input</p>
          <h2 class="panel-title">Describe your dataset</h2>
          <div class="import">
            <div class="dropzone" :class="{ 'dropzone--active': isDragging }" v-on="dropHandlers">
              <button type="button" class="button" :disabled="!schema" @click="importInput?.click()">
                Load a saved profile (JSON)
              </button>
              <p class="dropzone__hint">{{ isDragging ? "Drop the file to load it" : "or drop the file here" }}</p>
            </div>
            <div v-if="loadedProfileName" class="import__loaded">
              <p class="import__loaded-name">
                <span class="visually-hidden">Loaded profile: </span>{{ loadedProfileName }}
              </p>
              <button type="button" class="button button--ghost" @click="removeProfile">Remove</button>
            </div>
            <input
              ref="importInput"
              class="visually-hidden"
              type="file"
              accept=".json,application/json"
              tabindex="-1"
              aria-hidden="true"
              @change="importProfile"
            />
            <p v-if="importError" class="error-text" role="alert">{{ importError }}</p>
            <p class="import__message" role="status">{{ importMessage }}</p>
          </div>
        </div>

        <p v-if="errorMessage" class="error-text">{{ errorMessage }}</p>
        <p v-else-if="isLoading" class="muted-text">Loading schema…</p>

        <form v-else-if="schema" class="metadata-form" @submit.prevent="handleSubmit">
          <p class="metadata-form__legend">Fields marked with an asterisk (*) are required.</p>

          <div
            v-if="validationMessage"
            ref="validationBanner"
            class="metadata-validation-banner"
            role="alert"
            tabindex="-1"
          >
            {{ validationMessage }}
          </div>

          <SchemaField
            :schema="schema"
            :model-value="formData"
            path="metadata_profile"
            :errors="validationErrors"
            @update:model-value="updateFormData"
          />

          <div v-if="liveErrorCount" class="metadata-form__actions">
            <button type="submit" class="button">Show what is missing</button>
          </div>
        </form>
      </section>

      <aside class="results-panel" aria-label="Generated metadata profile">
        <div class="panel-header">
          <p class="panel-label">Output</p>
          <h2 class="panel-title">Generated metadata profile</h2>
          <p class="panel-summary">Created in your browser. Nothing is sent anywhere.</p>
        </div>

        <!-- Announces only when the profile becomes complete or incomplete, not every keystroke. -->
        <p class="visually-hidden" aria-live="polite">
          {{ profile ? "The metadata profile is complete and shown in the output." : "" }}
        </p>

        <div v-if="profile" class="metadata-json-card">
          <div class="metadata-json-card__actions">
            <button type="button" class="button" @click="downloadProfile">
              Download {{ profileFileName }}
            </button>
          </div>
          <pre class="metadata-json-output">{{ JSON.stringify(profile, null, 2) }}</pre>
        </div>

        <div v-else class="empty-state">
          <p>The metadata profile appears here as soon as all required fields are filled in correctly.</p>
        </div>
      </aside>
    </main>
  </div>
</template>
