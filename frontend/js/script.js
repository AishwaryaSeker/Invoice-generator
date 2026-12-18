const API =
  location.port === "8000"
    ? "/api/v1"
    : "http://127.0.0.1:8000/api/v1";

const STORAGE_KEYS = {
  templates: "inv_ref_templates",
  invoices: "inv_ref_invoices",
};

const DEFAULT_TEMPLATE = {
  template_id: 1,
  company_name: "Olivia Wilson",
  address: "123 Anywhere St., Any City",
  email: "hello@reallygreatsite.com",
  phone: "",
  tax_id: "",
  brand_color: "#3f3f46",
  font_style: "Inter",
  payment_method: "Cash",
  note: "Thank you for choosing us!",
  bank_details: "",
  logo_url: "",
};

const SAMPLE_INVOICE = {
  invoice_id: 1,
  invoice_number: "000001",
  invoice_date: "02 June, 2030",
  customer_name: "Studio Shodwe",
  customer_address: "123 Anywhere St., Any City",
  customer_email: "hello@reallygreatsite.com",
  currency: "$",
  payment_method: "Cash",
  note: "Thank you for choosing us!",
  items: [
    { product_name: "Logo", quantity: 1, unit_price: 500, total_price: 500 },
    { product_name: "Banner (2x6m)", quantity: 2, unit_price: 45, total_price: 90 },
    { product_name: "Poster (1x2m)", quantity: 3, unit_price: 55, total_price: 165 },
  ],
  grand_total: 755,
};

let activeTemplate = { ...DEFAULT_TEMPLATE };
let chatMessages = [
  {
    role: "assistant",
    content:
      "Describe the invoice in plain text, e.g. 'Billed to Studio Shodwe: Logo 1 for $500, Banner (2x6m) 2 for $45, Poster (1x2m) 3 for $55'.",
  },
];
let latestDraft = null;
let currentInvoice = { ...SAMPLE_INVOICE };
let backendOnline = false;

const el = (id) => document.getElementById(id);

function setBanner(msg) {
  const b = el("statusBanner");
  if (!b) return;
  b.textContent = msg;
  b.classList.toggle("hidden", !msg);
}

function readLocal(key, fallback = []) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (_) {
    return fallback;
  }
}

function writeLocal(key, val) {
  localStorage.setItem(key, JSON.stringify(val));
}

function formatMoney(symbol, value) {
  const num = Number(value || 0);
  return `${symbol}${Number.isInteger(num) ? num : num.toFixed(2)}`;
}

function formatPrettyDate(dateStr = new Date().toISOString().slice(0, 10)) {
  const d = new Date(`${dateStr}T00:00:00`);
  if (Number.isNaN(d.getTime())) return dateStr;
  return d.toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

function wavesSvg(accentColor = "#3f3f46") {
  return `
    <svg class="inv-waves" viewBox="0 0 800 220" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0,78 C165,62 290,115 435,175 C565,220 695,215 800,190 L800,220 L0,220 Z" fill="#d4d4d8" />
      <path d="M0,210 C190,108 385,112 560,136 C675,152 750,95 800,32 L800,220 L0,220 Z" fill="${accentColor}" />
    </svg>
  `;
}

function renderInvoiceSheet(inv, tpl = activeTemplate) {
  const sym = inv.currency || "$";
  const logoHtml = tpl.logo_url
    ? `<img src="${tpl.logo_url}" alt="Logo" />`
    : `YOUR<br/>LOGO`;
  const invNo = String(inv.invoice_number || "000001").padStart(6, "0");

  const rows = (inv.items || [])
    .map(
      (item) => `
      <tr>
        <td>${item.product_name}</td>
        <td>${item.quantity}</td>
        <td>${formatMoney(sym, item.unit_price)}</td>
        <td>${formatMoney(sym, item.total_price ?? item.quantity * item.unit_price)}</td>
      </tr>`
    )
    .join("");

  const total =
    inv.grand_total ??
    (inv.items || []).reduce((s, i) => s + Number(i.quantity || 0) * Number(i.unit_price || 0), 0);

  return `
    <div class="inv-sheet" style="font-family:${tpl.font_style || "Inter"}, sans-serif;">
      <div class="inv-top">
        <div class="inv-logo-box">${logoHtml}</div>
        <div>NO. ${invNo}</div>
      </div>

      <h1 class="inv-title">INVOICE</h1>

      <div class="inv-date"><strong>Date:</strong> ${inv.invoice_date || "02 June, 2030"}</div>

      <div class="inv-parties">
        <div>
          <strong>Billed to:</strong>
          <p>${inv.customer_name || "Studio Shodwe"}</p>
          <p>${inv.customer_address || "123 Anywhere St., Any City"}</p>
          <p>${inv.customer_email || "hello@reallygreatsite.com"}</p>
        </div>
        <div>
          <strong>From:</strong>
          <p>${tpl.company_name || "Olivia Wilson"}</p>
          <p>${tpl.address || "123 Anywhere St., Any City"}</p>
          <p>${tpl.email || "hello@reallygreatsite.com"}</p>
        </div>
      </div>

      <table class="inv-table">
        <thead>
          <tr>
            <th>Item</th>
            <th>Quantity</th>
            <th>Price</th>
            <th>Amount</th>
          </tr>
        </thead>
        <tbody>
          ${rows}
          <tr class="inv-total-row">
            <td colspan="2"></td>
            <td>Total</td>
            <td>${formatMoney(sym, total)}</td>
          </tr>
        </tbody>
      </table>

      <div class="inv-footer-note">
        <div><strong>Payment method:</strong> ${inv.payment_method || tpl.payment_method || "Cash"}</div>
        <div><strong>Note:</strong> ${inv.note || tpl.note || "Thank you for choosing us!"}</div>
      </div>

      ${wavesSvg(tpl.brand_color || "#3f3f46")}
    </div>
  `;
}

function goStep(step) {
  document.querySelectorAll(".panel").forEach((p) => p.classList.add("hidden"));
  el(`step${step}`).classList.remove("hidden");
  document.querySelectorAll("#stepNav button").forEach((b) => {
    b.classList.toggle("active", Number(b.dataset.step) === step);
  });
  if (step === 2) renderSavedTemplate();
  if (step === 4) el("invoiceDetails").innerHTML = renderInvoiceSheet(currentInvoice, activeTemplate);
  if (step === 5) loadHistory();
}

function populateTemplateForm(tpl) {
  el("companyName").value = tpl.company_name || "";
  el("companyAddress").value = tpl.address || "";
  el("companyEmail").value = tpl.email || "";
  el("companyPhone").value = tpl.phone || "";
  el("taxId").value = tpl.tax_id || "";
  el("brandColor").value = tpl.brand_color || "#3f3f46";
  el("fontStyle").value = tpl.font_style || "Inter";
  el("defaultPaymentMethod").value = tpl.payment_method || "Cash";
  el("defaultNote").value = tpl.note || "Thank you for choosing us!";
  el("bankDetails").value = tpl.bank_details || "";
}

function readFormTemplate() {
  return {
    template_id: activeTemplate?.template_id || Date.now(),
    company_name: el("companyName").value || "Olivia Wilson",
    address: el("companyAddress").value || "123 Anywhere St., Any City",
    email: el("companyEmail").value || "hello@reallygreatsite.com",
    phone: el("companyPhone").value || "",
    tax_id: el("taxId").value || "",
    brand_color: el("brandColor").value || "#3f3f46",
    font_style: el("fontStyle").value || "Inter",
    payment_method: el("defaultPaymentMethod").value || "Cash",
    note: el("defaultNote").value || "Thank you for choosing us!",
    bank_details: el("bankDetails").value || "",
    logo_url: activeTemplate?.logo_url || "",
  };
}

function renderLivePreview() {
  const draftTpl = readFormTemplate();
  el("liveTemplatePreview").innerHTML = renderInvoiceSheet(
    { ...currentInvoice, payment_method: draftTpl.payment_method, note: draftTpl.note },
    draftTpl
  );
}

["companyName", "companyAddress", "companyEmail", "brandColor", "fontStyle", "defaultPaymentMethod", "defaultNote"].forEach(
  (id) => el(id)?.addEventListener("input", renderLivePreview)
);

el("logoFile")?.addEventListener("change", (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    activeTemplate.logo_url = reader.result;
    renderLivePreview();
  };
  reader.readAsDataURL(file);
});

el("templateForm").onsubmit = async (e) => {
  e.preventDefault();
  activeTemplate = readFormTemplate();

  if (backendOnline) {
    try {
      const url = activeTemplate.backend_id
        ? `${API}/templates/${activeTemplate.backend_id}`
        : `${API}/templates`;
      const method = activeTemplate.backend_id ? "PUT" : "POST";
      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(activeTemplate),
      });
      if (res.ok) {
        const saved = await res.json();
        activeTemplate.backend_id = saved.template_id;
      }
    } catch (_) {}
  }

  const list = readLocal(STORAGE_KEYS.templates).filter((t) => t.template_id !== activeTemplate.template_id);
  list.unshift(activeTemplate);
  writeLocal(STORAGE_KEYS.templates, list);

  renderSavedTemplate();
  goStep(2);
};

function renderSavedTemplate() {
  el("savedTemplateView").innerHTML = renderInvoiceSheet(currentInvoice, activeTemplate);
}

el("editTemplateBtn").onclick = () => goStep(1);
el("toChatBtn").onclick = () => goStep(3);

function parseDraftFromText(text) {
  const customerMatch = text.match(/(?:billed to|to)\s+([A-Za-z0-9 &.,'-]+?)(?::|,|$)/i);
  const customerName = customerMatch ? customerMatch[1].trim() : "Studio Shodwe";
  const currency = text.includes("₹") || /\binr\b/i.test(text) ? "₹" : "$";

  const items = [];
  const itemRegex = /([A-Za-z0-9 ()x-]+?)\s+(\d+)\s+(?:for|@|x)?\s*(?:[$₹])?\s*(\d+(?:\.\d+)?)/gi;
  let match;
  while ((match = itemRegex.exec(text)) !== null) {
    const qty = Number(match[2]);
    const price = Number(match[3]);
    items.push({
      product_name: match[1].replace(/^(?:billed to|to)\s+[^:]+:\s*/i, "").trim(),
      quantity: qty,
      unit_price: price,
      total_price: qty * price,
    });
  }

  if (!items.length) {
    const nums = [...text.matchAll(/\b(\d+(?:\.\d+)?)\b/g)].map((m) => Number(m[1]));
    const qty = nums[0] || 1;
    const price = nums[1] || 100;
    items.push({
      product_name: text.trim() || "Design Item",
      quantity: qty,
      unit_price: price,
      total_price: qty * price,
    });
  }

  return {
    customer_name: customerName,
    customer_address: "123 Anywhere St., Any City",
    customer_email: "hello@reallygreatsite.com",
    currency,
    payment_method: activeTemplate.payment_method || "Cash",
    note: activeTemplate.note || "Thank you for choosing us!",
    items,
  };
}

function renderChatAndDraft() {
  el("chatMessages").innerHTML = chatMessages
    .map((m) => `<div class="msg ${m.role}">${m.content}</div>`)
    .join("");

  if (!latestDraft) {
    el("draftPreview").textContent = "No items extracted yet.";
    el("confirmDraftBtn").disabled = true;
    return;
  }

  const sym = latestDraft.currency || "$";
  const itemsHtml = (latestDraft.items || [])
    .map((i) => `<li>${i.product_name} — Qty: ${i.quantity} @ ${formatMoney(sym, i.unit_price)}</li>`)
    .join("");

  el("draftPreview").innerHTML = `
    <p><strong>Billed to:</strong> ${latestDraft.customer_name}</p>
    <ul>${itemsHtml}</ul>`;
  el("confirmDraftBtn").disabled = !(latestDraft.items && latestDraft.items.length);
}

el("chatForm").onsubmit = async (e) => {
  e.preventDefault();
  const msg = el("chatInput").value.trim();
  if (!msg) return;
  el("chatInput").value = "";

  chatMessages.push({ role: "user", content: msg });
  latestDraft = parseDraftFromText(msg);

  if (backendOnline) {
    try {
      const res = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg, template_id: activeTemplate?.backend_id }),
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.messages) && data.messages.length) chatMessages = data.messages;
        if (data.extracted_draft?.items?.length) latestDraft = data.extracted_draft;
      }
    } catch (_) {}
  }

  chatMessages.push({
    role: "assistant",
    content: `Draft extracted for ${latestDraft.customer_name} (${latestDraft.items.length} item(s)). Click "Confirm & Generate Invoice".`,
  });
  renderChatAndDraft();
};

el("confirmDraftBtn").onclick = async () => {
  if (!latestDraft) return;
  const existing = readLocal(STORAGE_KEYS.invoices, [SAMPLE_INVOICE]);
  const nextSeq = String(existing.length + 1).padStart(6, "0");
  const grandTotal = (latestDraft.items || []).reduce(
    (sum, i) => sum + Number(i.quantity || 0) * Number(i.unit_price || 0),
    0
  );

  const invoice = {
    invoice_id: Date.now(),
    invoice_number: nextSeq,
    invoice_date: formatPrettyDate(),
    iso_date: new Date().toISOString().slice(0, 10),
    customer_name: latestDraft.customer_name,
    customer_address: latestDraft.customer_address || "123 Anywhere St., Any City",
    customer_email: latestDraft.customer_email || "hello@reallygreatsite.com",
    currency: latestDraft.currency || "$",
    payment_method: activeTemplate.payment_method || "Cash",
    note: activeTemplate.note || "Thank you for choosing us!",
    items: latestDraft.items,
    grand_total: grandTotal,
  };

  currentInvoice = invoice;
  writeLocal(STORAGE_KEYS.invoices, [invoice, ...existing]);
  goStep(4);
};

el("downloadPdfBtn").onclick = () => window.print();

el("shareInvoiceBtn").onclick = () => {
  navigator.clipboard?.writeText(`${location.origin}${location.pathname}?invoice=${currentInvoice.invoice_id}`);
  setBanner(`Copied share link for NO. ${String(currentInvoice.invoice_number).padStart(6, "0")}.`);
};

function loadHistory() {
  let list = readLocal(STORAGE_KEYS.invoices, [SAMPLE_INVOICE]);
  const search = (el("searchInv").value || "").trim().toLowerCase();
  const start = el("startDate").value;
  const end = el("endDate").value;

  if (search) {
    list = list.filter(
      (i) =>
        String(i.invoice_number || "").toLowerCase().includes(search) ||
        String(i.customer_name || "").toLowerCase().includes(search)
    );
  }
  if (start) list = list.filter((i) => (i.iso_date || "") >= start);
  if (end) list = list.filter((i) => (i.iso_date || "") <= end);

  el("historyList").innerHTML = `
    <table>
      <thead><tr><th>Number</th><th>Billed To</th><th>Date</th><th>Total</th><th>Action</th></tr></thead>
      <tbody>
        ${list
          .map(
            (inv) => `
          <tr>
            <td>NO. ${String(inv.invoice_number).padStart(6, "0")}</td>
            <td>${inv.customer_name}</td>
            <td>${inv.invoice_date}</td>
            <td>${formatMoney(inv.currency || "$", inv.grand_total)}</td>
            <td><button type="button" onclick="openInvoice(${inv.invoice_id})">View</button></td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

window.openInvoice = (id) => {
  const list = readLocal(STORAGE_KEYS.invoices, [SAMPLE_INVOICE]);
  const found = list.find((i) => Number(i.invoice_id) === Number(id));
  if (!found) return;
  currentInvoice = found;
  goStep(4);
};

el("filterInvBtn").onclick = loadHistory;
document.querySelectorAll("#stepNav button").forEach((b) => (b.onclick = () => goStep(Number(b.dataset.step))));

(async function bootstrap() {
  const savedTemplates = readLocal(STORAGE_KEYS.templates);
  if (savedTemplates.length) activeTemplate = { ...DEFAULT_TEMPLATE, ...savedTemplates[0] };

  const savedInvoices = readLocal(STORAGE_KEYS.invoices);
  if (!savedInvoices.length) {
    writeLocal(STORAGE_KEYS.invoices, [SAMPLE_INVOICE]);
  } else {
    currentInvoice = savedInvoices[0];
  }

  populateTemplateForm(activeTemplate);
  renderLivePreview();
  renderChatAndDraft();

  try {
    const res = await fetch(`${API}/templates`, { signal: AbortSignal.timeout(1200) });
    backendOnline = res.ok;
  } catch (_) {
    backendOnline = false;
  }

  el("modeBadge").textContent = backendOnline ? "Backend Connected" : "Local Demo Mode";
  if (!backendOnline) {
    
  }
})();