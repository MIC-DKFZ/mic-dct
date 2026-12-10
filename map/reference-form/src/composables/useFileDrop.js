// SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
// SPDX-License-Identifier: Apache-2.0

import { onBeforeUnmount, onMounted, ref } from "vue";

// Drag and drop of one file onto an upload area (Duplicate Check: hash file, Metadata Profile: saved
// profile). The dropped file goes through the same checks as one chosen in the file dialog.
//   canDrop(): whether a file can be taken now (e.g. not while a search runs)
//   onFile(file): called with the dropped file
//   onTooMany(): called when several files are dropped at once
export const useFileDrop = ({ canDrop = () => true, onFile, onTooMany }) => {
  const isDragging = ref(false);

  const isFileDrag = (event) => Array.from(event.dataTransfer?.types ?? []).includes("Files");

  const handleDragOver = (event) => {
    if (!isFileDrag(event)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = canDrop() ? "copy" : "none";
    isDragging.value = canDrop();
  };

  const handleDragLeave = (event) => {
    if (!event.currentTarget.contains(event.relatedTarget)) isDragging.value = false;
  };

  const handleDrop = (event) => {
    event.preventDefault();
    isDragging.value = false;
    if (!canDrop()) return;
    const files = Array.from(event.dataTransfer?.files ?? []);
    if (files.length > 1) onTooMany?.();
    else if (files.length) onFile(files[0]);
  };

  // A file dropped next to the upload area would otherwise be opened by the browser, leaving the page.
  const ignoreFileDrop = (event) => {
    if (isFileDrag(event)) event.preventDefault();
  };
  onMounted(() => {
    window.addEventListener("dragover", ignoreFileDrop);
    window.addEventListener("drop", ignoreFileDrop);
  });
  onBeforeUnmount(() => {
    window.removeEventListener("dragover", ignoreFileDrop);
    window.removeEventListener("drop", ignoreFileDrop);
  });

  // Bind to the upload area: v-on="dropHandlers".
  const dropHandlers = { dragenter: handleDragOver, dragover: handleDragOver, dragleave: handleDragLeave, drop: handleDrop };
  return { isDragging, dropHandlers };
};
