(function () {
  "use strict";

  const API_BASE = "";

  function $(sel) {
    return document.querySelector(sel);
  }

  function setStatus(message, kind) {
    const el = $("#global-status");
    el.textContent = message || "";
    el.classList.remove("is-busy", "is-error", "is-ok");
    if (kind) el.classList.add("is-" + kind);
  }

  function errorFromBodyText(text, res) {
    try {
      const data = JSON.parse(text);
      if (data && data.detail !== undefined) {
        if (typeof data.detail === "string") return data.detail;
        if (Array.isArray(data.detail)) {
          return data.detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
        }
        return JSON.stringify(data.detail);
      }
    } catch (_) {
      /* not JSON */
    }
    if (text && text.trim()) return text.trim();
    return res.statusText || "Request failed";
  }

  async function apiGet(path) {
    const res = await fetch(API_BASE + path, { headers: { Accept: "application/json" } });
    const text = await res.text();
    let body;
    try {
      body = JSON.parse(text);
    } catch (_) {
      body = text;
    }
    if (!res.ok) throw new Error(errorFromBodyText(text, res));
    return body;
  }

  async function apiPostForm(path, formData) {
    const res = await fetch(API_BASE + path, { method: "POST", body: formData });
    const text = await res.text();
    let body;
    try {
      body = JSON.parse(text);
    } catch (_) {
      body = text;
    }
    if (!res.ok) throw new Error(errorFromBodyText(text, res));
    return body;
  }

  async function apiPostJson(path, payload) {
    const res = await fetch(API_BASE + path, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
    });
    const text = await res.text();
    let body;
    try {
      body = JSON.parse(text);
    } catch (_) {
      body = text;
    }
    if (!res.ok) throw new Error(errorFromBodyText(text, res));
    return body;
  }

  function showPre(id, data) {
    const el = document.getElementById(id);
    if (!el) return;
    el.hidden = false;
    el.textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  }

  let lastExtractedText = "";

  /* Navigation */
  const titles = {
    overview: "Overview",
    upload: "Upload",
    process: "Process & OCR",
    classify: "Classify",
  };

  function activateSection(name) {
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.section === name);
    });
    document.querySelectorAll(".panel").forEach((p) => {
      p.classList.remove("is-visible");
      p.hidden = true;
    });
    const panel = document.getElementById("section-" + name);
    if (panel) {
      panel.hidden = false;
      panel.classList.add("is-visible");
    }
    const title = $("#page-title");
    if (title) title.textContent = titles[name] || name;
  }

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => activateSection(btn.dataset.section));
  });

  /* Overview */
  $("#btn-root")?.addEventListener("click", async () => {
    setStatus("Calling GET / …", "busy");
    try {
      const data = await apiGet("/");
      showPre("out-root", data);
      setStatus("Done.", "ok");
    } catch (e) {
      setStatus(e.message, "error");
    }
  });

  $("#btn-health")?.addEventListener("click", async () => {
    setStatus("Calling GET /documents/health …", "busy");
    try {
      const data = await apiGet("/documents/health");
      showPre("out-health", data);
      setStatus("Done.", "ok");
    } catch (e) {
      setStatus(e.message, "error");
    }
  });

  /* Upload */
  $("#form-upload")?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const fd = new FormData(form);
    setStatus("Uploading …", "busy");
    try {
      const data = await apiPostForm("/documents/upload", fd);
      showPre("out-upload", data);
      setStatus("Upload saved.", "ok");
    } catch (e) {
      setStatus(e.message, "error");
    }
  });

  $("#btn-upload-alias")?.addEventListener("click", async () => {
    const form = $("#form-upload");
    if (!form) return;
    const fd = new FormData(form);
    setStatus("Uploading (alias) …", "busy");
    try {
      const data = await apiPostForm("/upload", fd);
      showPre("out-upload", data);
      setStatus("Upload saved via /upload.", "ok");
    } catch (e) {
      setStatus(e.message, "error");
    }
  });

  /* Process */
  $("#form-process")?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const fd = new FormData(form);
    setStatus("Processing (may run OCR) …", "busy");
    try {
      const data = await apiPostForm("/documents/process", fd);
      lastExtractedText = data.extracted_text || "";
      showPre("out-process", data);
      setStatus("Extraction complete.", "ok");
    } catch (e) {
      setStatus(e.message, "error");
    }
  });

  $("#btn-to-classify")?.addEventListener("click", () => {
    if (!lastExtractedText) {
      setStatus("Run Process first or paste text manually.", "error");
      return;
    }
    const ta = $("#classify-text");
    if (ta) ta.value = lastExtractedText;
    activateSection("classify");
    setStatus("Text copied to Classify tab.", "ok");
  });

  /* Classify */
  $("#form-classify")?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const text = $("#classify-text")?.value?.trim() || "";
    if (!text) {
      setStatus("Enter text to classify.", "error");
      return;
    }
    setStatus("Classifying with LLM …", "busy");
    $("#classify-result").hidden = true;
    $("#out-classify-raw").hidden = true;
    try {
      const data = await apiPostJson("/documents/classify", { text });
      showPre("out-classify-raw", data);
      $("#out-classify-raw").hidden = false;
      $("#cr-type").textContent = data.document_type;
      $("#cr-confidence").textContent =
        "Confidence: " + (typeof data.confidence === "number" ? data.confidence.toFixed(2) : data.confidence);
      $("#cr-reason").textContent = data.reason || "";
      $("#classify-result").hidden = false;
      setStatus("Classification complete.", "ok");
    } catch (e) {
      setStatus(e.message, "error");
    }
  });

  $("#btn-clear-classify")?.addEventListener("click", () => {
    const ta = $("#classify-text");
    if (ta) ta.value = "";
    $("#classify-result").hidden = true;
    $("#out-classify-raw").hidden = true;
    setStatus("");
  });
})();
