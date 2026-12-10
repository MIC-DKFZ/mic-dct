<!-- SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors. -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { isFieldVisible } from "../utils/schemaConditions";

defineOptions({
  name: "SchemaField",
});

const props = defineProps({
  schema: { type: Object, required: true },
  modelValue: { type: [String, Number, Object, Array], default: null },
  fieldKey: { type: String, default: "" },
  path: { type: String, default: "" },
  required: { type: Boolean, default: false },
  level: { type: Number, default: 0 },
  errors: { type: Object, default: () => ({}) },
});

const emit = defineEmits(["update:modelValue"]);

const itemSchema = computed(() => props.schema.items ?? {});
const objectValue = computed(() => props.modelValue ?? {});
const arrayValue = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const requiredFields = computed(() => new Set(props.schema.required ?? []));
// Fields that depend on another answer (x-visible-if) appear only when that answer is given.
const visibleProperties = computed(() =>
  Object.entries(props.schema.properties ?? {}).filter(([, childSchema]) =>
    isFieldVisible(childSchema, objectValue.value)
  )
);
const fieldId = computed(() => props.path.replace(/[^a-zA-Z0-9_-]+/g, "-"));
const isPrimitiveArray = computed(() => !["object", "array"].includes(itemSchema.value.type));
const fieldError = computed(() => singleNumberError.value || props.errors?.[props.path] || "");
const controlDescribedBy = computed(
  () =>
    [props.schema.description && `${fieldId.value}-description`, fieldError.value && `${fieldId.value}-error`]
      .filter(Boolean)
      .join(" ") || undefined
);
const hasNestedErrors = computed(() =>
  Object.keys(props.errors ?? {}).some((errorPath) => errorPath.startsWith(`${props.path}.`))
);

const createDefaultValue = (schema) => {
  if (!schema || typeof schema !== "object") return "";

  if (schema.default !== undefined) {
    return typeof schema.default === "object"
      ? JSON.parse(JSON.stringify(schema.default))
      : schema.default;
  }

  if (schema.type === "object") {
    return Object.fromEntries(
      Object.entries(schema.properties ?? {}).map(([key, childSchema]) => [key, createDefaultValue(childSchema)])
    );
  }

  // A list that needs a minimum number of entries (e.g. the 2 datasets of an overlap statement)
  // starts with that many empty fields.
  if (schema.type === "array") {
    return Array.from({ length: schema.minItems ?? 0 }, () => createDefaultValue(schema.items));
  }

  if (schema.type === "integer" || schema.type === "number") {
    return null;
  }

  return "";
};

const isTextarea = computed(() => {
  if (props.schema.type !== "string" || props.schema.enum?.length) return false;
  return /(description|notes|method|reference)/i.test(props.fieldKey) || props.fieldKey === "additional_notes";
});

const isDateField = computed(() => props.schema.format === "date");
const isNumberField = computed(() => props.schema.type === "integer" || props.schema.type === "number");

// A native <input type="number"> rejects a letter before any JS ever sees it, so there is no event to
// react to and the field just silently stays empty — a typed "ww" produces no feedback at all. Instead,
// numbers are plain text inputs that accept every keystroke and are validated as the person types: a
// character that can never be part of a number (a letter, a second dash, …) shows an error immediately,
// while an incomplete-but-still-possible number (a lone "-" while typing "-5") is only flagged on blur,
// so the field does not flash an error on every keystroke of a number that is still being typed.
const numberCharPattern = (fieldSchema) => {
  let chars = "0-9";
  if (fieldSchema?.minimum === undefined || fieldSchema.minimum < 0) chars += "\\-";
  if (fieldSchema?.type === "number") chars += "\\.";
  return new RegExp(`^[${chars}]*$`);
};
const isCompleteNumber = (fieldSchema, raw) => {
  if (raw === "") return true;
  return (fieldSchema?.type === "number" ? /^-?\d+(\.\d+)?$/ : /^-?\d+$/).test(raw);
};
const numberErrorMessage = (label) => `${label} must be a number.`;

const singleNumberText = ref(
  props.modelValue === null || props.modelValue === undefined ? "" : String(props.modelValue)
);
const singleNumberError = ref("");
let suppressSingleSync = false;
watch(
  () => props.modelValue,
  (value) => {
    if (suppressSingleSync) {
      suppressSingleSync = false;
      return;
    }
    singleNumberText.value = value === null || value === undefined ? "" : String(value);
    singleNumberError.value = "";
  }
);
const singleNumberLabel = computed(() => props.schema.title || props.fieldKey || "This field");

const onNumberInput = (event) => {
  const raw = event.target.value;
  singleNumberText.value = raw;
  suppressSingleSync = true;

  if (!numberCharPattern(props.schema).test(raw)) {
    singleNumberError.value = numberErrorMessage(singleNumberLabel.value);
    emit("update:modelValue", null);
    return;
  }
  singleNumberError.value = "";
  emit("update:modelValue", isCompleteNumber(props.schema, raw) && raw !== "" ? Number(raw) : null);
};

const onNumberBlur = () => {
  if (singleNumberText.value !== "" && !isCompleteNumber(props.schema, singleNumberText.value)) {
    singleNumberError.value = numberErrorMessage(singleNumberLabel.value);
  }
};

const arrayNumberText = reactive({});
const arrayNumberError = reactive({});
const getArrayNumberText = (index) => {
  if (arrayNumberText[index] !== undefined) return arrayNumberText[index];
  const value = arrayValue.value[index];
  return value === null || value === undefined ? "" : String(value);
};

const onArrayNumberInput = (index, event) => {
  const raw = event.target.value;
  arrayNumberText[index] = raw;

  if (!numberCharPattern(itemSchema.value).test(raw)) {
    arrayNumberError[index] = numberErrorMessage(getArrayItemLabel(index));
    updateArrayItem(index, null);
    return;
  }
  arrayNumberError[index] = "";
  updateArrayItem(index, isCompleteNumber(itemSchema.value, raw) && raw !== "" ? Number(raw) : null);
};

const onArrayNumberBlur = (index) => {
  const raw = getArrayNumberText(index);
  if (raw !== "" && !isCompleteNumber(itemSchema.value, raw)) {
    arrayNumberError[index] = numberErrorMessage(getArrayItemLabel(index));
  }
};

const updatePrimitiveValue = (event) => {
  const nextValue = event.target.value;

  if (props.schema.type === "integer" || props.schema.type === "number") {
    emit("update:modelValue", nextValue === "" ? null : Number(nextValue));
    return;
  }

  emit("update:modelValue", nextValue);
};

const updateObjectField = (key, value) => {
  emit("update:modelValue", {
    ...objectValue.value,
    [key]: value,
  });
};

const addArrayItem = () => {
  emit("update:modelValue", [...arrayValue.value, createDefaultValue(itemSchema.value)]);
};

const updateArrayItem = (index, value) => {
  const nextItems = arrayValue.value.slice();
  nextItems[index] = value;
  emit("update:modelValue", nextItems);
};

const removeArrayItem = (index) => {
  emit(
    "update:modelValue",
    arrayValue.value.filter((_, itemIndex) => itemIndex !== index)
  );
};

// Name of one entry, e.g. "Source dataset"; used for the entry headings and the button labels.
const itemLabel = computed(() => itemSchema.value.title || (props.schema.title || "Entry").replace(/s$/i, ""));
const lowerFirst = (text) => text.charAt(0).toLowerCase() + text.slice(1);

const getArrayItemLabel = (index) => `${itemLabel.value} ${index + 1}`;

const itemError = (index) => arrayNumberError[index] || props.errors?.[`${props.path}.${index}`] || "";

const updatePrimitiveArrayItem = (index, event) => {
  const nextValue =
    itemSchema.value.type === "integer" || itemSchema.value.type === "number"
      ? event.target.value === ""
        ? null
        : Number(event.target.value)
      : event.target.value;

  updateArrayItem(index, nextValue);
};
</script>

<template>
  <section
    v-if="schema.type === 'object'"
    :class="['metadata-group', { 'metadata-group--invalid': fieldError || hasNestedErrors }]"
  >
    <!-- The form's own title and description (level 0) are covered by the page heading and introduction. -->
    <div v-if="level > 0 && (schema.title || schema.description)" class="metadata-group__header">
      <h3 v-if="schema.title" class="metadata-group__title metadata-group__title--nested">
        {{ schema.title }}
      </h3>
      <p v-if="schema.description" class="metadata-group__description">
        {{ schema.description }}
      </p>
    </div>
    <p v-if="fieldError" class="metadata-field__error">
      {{ fieldError }}
    </p>

    <div class="metadata-group__body">
      <SchemaField
        v-for="[childKey, childSchema] in visibleProperties"
        :key="`${path}.${childKey}`"
        :schema="childSchema"
        :model-value="objectValue[childKey]"
        :field-key="childKey"
        :path="path ? `${path}.${childKey}` : childKey"
        :required="requiredFields.has(childKey)"
        :level="level + 1"
        :errors="errors"
        @update:model-value="updateObjectField(childKey, $event)"
      />
    </div>
  </section>

  <section
    v-else-if="schema.type === 'array'"
    :class="['metadata-array', { 'metadata-array--invalid': fieldError || hasNestedErrors }]"
  >
    <div class="metadata-array__header">
      <div>
        <h3 class="metadata-array__title">
          {{ schema.title || fieldKey }}
          <span v-if="required" class="metadata-required" aria-hidden="true">*</span>
        </h3>
        <p v-if="schema.description" class="metadata-array__description">
          {{ schema.description }}
        </p>
      </div>

      <button
        type="button"
        class="prototype-clear-button"
        :aria-describedby="fieldError ? `${fieldId}-error` : undefined"
        @click="addArrayItem"
      >
        Add {{ lowerFirst(itemLabel) }}
      </button>
    </div>
    <p v-if="fieldError" :id="`${fieldId}-error`" class="metadata-field__error">
      {{ fieldError }}
    </p>

    <div v-if="arrayValue.length" class="metadata-array__items">
      <div
        v-for="(item, index) in arrayValue"
        :key="`${path}.${index}`"
        class="metadata-array__item"
      >
        <div class="metadata-array__item-header">
          <p class="metadata-array__item-title">{{ getArrayItemLabel(index) }}</p>
          <button
            type="button"
            class="prototype-clear-button"
            :aria-label="`Remove ${lowerFirst(getArrayItemLabel(index))}`"
            @click="removeArrayItem(index)"
          >
            Remove
          </button>
        </div>

        <div v-if="isPrimitiveArray" class="metadata-field">
          <label class="metadata-field__label" :for="`${fieldId}-${index}`">
            {{ getArrayItemLabel(index) }}
          </label>

          <select
            v-if="itemSchema.enum?.length"
            :id="`${fieldId}-${index}`"
            :aria-invalid="itemError(index) ? 'true' : undefined"
            :aria-describedby="itemError(index) ? `${fieldId}-${index}-error` : undefined"
            :class="['metadata-field__control', { 'metadata-field__control--invalid': itemError(index) }]"
            :value="item ?? ''"
            @change="updatePrimitiveArrayItem(index, $event)"
          >
            <option value="">Select an option</option>
            <option v-for="option in itemSchema.enum" :key="option" :value="option">
              {{ option }}
            </option>
          </select>

          <input
            v-else
            :id="`${fieldId}-${index}`"
            :aria-invalid="itemError(index) ? 'true' : undefined"
            :aria-describedby="itemError(index) ? `${fieldId}-${index}-error` : undefined"
            :class="['metadata-field__control', { 'metadata-field__control--invalid': itemError(index) }]"
            :type="itemSchema.format === 'date' ? 'date' : 'text'"
            :inputmode="itemSchema.type === 'integer' ? 'numeric' : itemSchema.type === 'number' ? 'decimal' : undefined"
            :value="itemSchema.type === 'integer' || itemSchema.type === 'number' ? getArrayNumberText(index) : (item ?? '')"
            @input="itemSchema.type === 'integer' || itemSchema.type === 'number' ? onArrayNumberInput(index, $event) : updatePrimitiveArrayItem(index, $event)"
            @blur="itemSchema.type === 'integer' || itemSchema.type === 'number' ? onArrayNumberBlur(index) : undefined"
          />

          <p v-if="itemError(index)" :id="`${fieldId}-${index}-error`" class="metadata-field__error">
            {{ itemError(index) }}
          </p>
        </div>

        <SchemaField
          v-else
          :schema="itemSchema"
          :model-value="item"
          :field-key="`${fieldKey}_${index}`"
          :path="`${path}.${index}`"
          :level="level + 1"
          :errors="errors"
          @update:model-value="updateArrayItem(index, $event)"
        />
      </div>
    </div>

    <p v-else class="metadata-array__empty">
      No entries added yet.
    </p>
  </section>

  <div v-else class="metadata-field">
    <div class="metadata-field__label-row">
      <label class="metadata-field__label" :for="fieldId">
        <span>
          {{ schema.title || fieldKey }}
          <span v-if="required" class="metadata-required" aria-hidden="true">*</span>
        </span>
      </label>
    </div>
    <p v-if="schema.description" :id="`${fieldId}-description`" class="metadata-field__description">
      {{ schema.description }}
    </p>

    <select
      v-if="schema.enum?.length"
      :id="fieldId"
      :aria-invalid="fieldError ? 'true' : undefined"
      :aria-describedby="controlDescribedBy"
      :aria-required="required ? 'true' : undefined"
      :class="['metadata-field__control', { 'metadata-field__control--invalid': fieldError }]"
      :value="modelValue ?? ''"
      @change="updatePrimitiveValue"
    >
      <option value="">Select an option</option>
      <option v-for="option in schema.enum" :key="option" :value="option">
        {{ option }}
      </option>
    </select>

    <textarea
      v-else-if="isTextarea"
      :id="fieldId"
      :aria-invalid="fieldError ? 'true' : undefined"
      :aria-describedby="controlDescribedBy"
      :aria-required="required ? 'true' : undefined"
      :class="['metadata-field__control', 'metadata-field__control--textarea', { 'metadata-field__control--invalid': fieldError }]"
      :value="modelValue ?? ''"
      rows="4"
      @input="updatePrimitiveValue"
    />

    <input
      v-else
      :id="fieldId"
      :aria-invalid="fieldError ? 'true' : undefined"
      :aria-describedby="controlDescribedBy"
      :aria-required="required ? 'true' : undefined"
      :class="['metadata-field__control', { 'metadata-field__control--invalid': fieldError }]"
      :type="isDateField ? 'date' : 'text'"
      :inputmode="schema.type === 'integer' ? 'numeric' : schema.type === 'number' ? 'decimal' : undefined"
      :value="isNumberField ? singleNumberText : (modelValue ?? '')"
      @input="isNumberField ? onNumberInput($event) : updatePrimitiveValue($event)"
      @blur="isNumberField ? onNumberBlur() : undefined"
    />

    <p v-if="fieldError" :id="`${fieldId}-error`" class="metadata-field__error">
      {{ fieldError }}
    </p>
  </div>
</template>
