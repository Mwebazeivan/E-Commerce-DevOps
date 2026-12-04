const appRoot = document.querySelector("#app-root");
const sidebar = document.querySelector("#sidebar");
const breadcrumb = document.querySelector("#breadcrumb");
const sidebarStatus = document.querySelector("#sidebar-status");
const sidebarIndicator = document.querySelector("#sidebar-indicator");
const menuButton = document.querySelector("#menu-button");
const logoutButton = document.querySelector("#logout-button");
const userLabel = document.querySelector("#user-label");
let currentUser = null;

const productIcons = {
  coffee: "☕",
  tea: "🍵",
  mug: "◉",
};

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

async function requestJson(path, options = {}) {
  const response = await fetch(path, {
    cache: "no-store",
    ...options,
  });
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  return result;
}

function authView(mode, message = "") {
  const registering = mode === "register";
  document.body.classList.add("auth-mode");
  appRoot.innerHTML = `
    <section class="auth-layout" aria-label="Customer account">
      <div class="auth-card">
        <div class="auth-brand">
          <span class="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none"><path d="M19.5 4.5C11.3 4.5 6 8.2 6 14.2c0 2.4 1.7 4.1 4.1 4.1 6 0 9.4-5.8 9.4-13.8Z" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 20c2.6-4.1 5.7-7.1 10-9.6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
          </span>
          Kijani Market
        </div>
        <span class="eyebrow">CUSTOMER ACCOUNT</span>
        <h1>${registering ? "Create your account" : "Welcome back"}</h1>
        <p class="auth-intro">${registering
          ? "Register to view the sample catalogue and place a test order."
          : "Sign in to continue to your Kijani Market dashboard."}</p>
        <div class="auth-tabs" role="tablist" aria-label="Account action">
          <button class="auth-tab" type="button" data-auth-mode="login" role="tab" aria-selected="${!registering}">Sign in</button>
          <button class="auth-tab" type="button" data-auth-mode="register" role="tab" aria-selected="${registering}">Create account</button>
        </div>
        <form class="auth-form" id="auth-form" data-mode="${mode}">
          <div>
            <label class="field-label" for="auth-username">Username</label>
            <input class="field-control" id="auth-username" name="username" type="text" minlength="3" maxlength="32" pattern="[A-Za-z0-9]+" autocomplete="username" required>
          </div>
          <div>
            <label class="field-label" for="auth-password">Password</label>
            <input class="field-control" id="auth-password" name="password" type="password" minlength="12" maxlength="128" autocomplete="${registering ? "new-password" : "current-password"}" required>
          </div>
          ${registering ? '<p class="auth-hint">Use 3–32 letters or numbers for your username and 12–128 characters for your password.</p>' : ""}
          <button class="button button-primary" type="submit">${registering ? "Create account" : "Sign in"}</button>
          <p class="auth-feedback" id="auth-feedback" role="status" aria-live="polite">${escapeHtml(message)}</p>
        </form>
      </div>
      <aside class="auth-aside">
        <span class="eyebrow">KIJANI MARKET · DEVOPS LAB</span>
        <h2>A better way to run your everyday shop.</h2>
        <p>Explore the live sample catalogue and place a test order in this deployed e-commerce system.</p>
        <div class="auth-points">
          <div class="auth-point"><span class="auth-check" aria-hidden="true">✓</span>Personal customer account</div>
          <div class="auth-point"><span class="auth-check" aria-hidden="true">✓</span>Protected catalogue and order APIs</div>
          <div class="auth-point"><span class="auth-check" aria-hidden="true">✓</span>Passwords stored as secure hashes</div>
        </div>
      </aside>
    </section>`;

  document.querySelectorAll("[data-auth-mode]").forEach((button) => {
    button.addEventListener("click", () => authView(button.dataset.authMode));
  });
  document.querySelector("#auth-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const submit = form.querySelector('button[type="submit"]');
    const feedback = document.querySelector("#auth-feedback");
    const payload = {
      username: form.elements.username.value,
      password: form.elements.password.value,
    };
    submit.disabled = true;
    feedback.className = "auth-feedback";
    feedback.textContent = registering ? "Creating your account…" : "Signing in…";
    try {
      const result = await requestJson(`/api/auth/${form.dataset.mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      currentUser = result.user;
      showDashboard();
    } catch (error) {
      feedback.textContent = error.message;
      submit.disabled = false;
    }
  });
}

function showDashboard() {
  document.body.classList.remove("auth-mode");
  userLabel.textContent = currentUser ? `Signed in as ${currentUser.username}` : "";
  navigate();
}

function setServiceStatus(isOnline, message) {
  sidebarStatus.textContent = message;
  sidebarIndicator.classList.toggle("offline", !isOnline);
}

function overviewView() {
  return `
    <section class="hero">
      <span class="eyebrow">01 / SYSTEM OVERVIEW</span>
      <h1>Kijani Market DevOps Lab</h1>
      <p>A repeatable, secure deployment for a small retailer's product catalogue and order API.</p>
      <div class="hero-actions">
        <a class="button button-primary" href="#network">
          Explore network plan
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
        </a>
        <a class="button button-secondary" href="#deployment">
          View API deployment
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
        </a>
      </div>
    </section>

    <div class="section-heading">
      <div><h2>System signals</h2><p>Live checks from the service running on this host.</p></div>
      <span class="section-note">Updated when this page loads</span>
    </div>
    <section class="metric-grid" aria-label="System status">
      <article class="metric-card">
        <div class="metric-label">API SERVICE <span class="live-indicator" id="api-indicator"></span></div>
        <div class="metric-value" id="api-health">Checking</div>
        <div class="metric-foot">GET /healthz</div>
      </article>
      <article class="metric-card">
        <div class="metric-label">CATALOGUE</div>
        <div class="metric-value" id="product-count">—</div>
        <div class="metric-foot">Sample products in memory</div>
      </article>
      <article class="metric-card">
        <div class="metric-label">ORDERS THIS SESSION</div>
        <div class="metric-value" id="order-count">—</div>
        <div class="metric-foot">Resets when the service restarts</div>
      </article>
    </section>

    <section class="content-grid">
      <article class="panel">
        <header class="panel-header"><h3>Product catalogue</h3><span class="panel-kicker">GET /api/products</span></header>
        <div class="product-list" id="product-list"><div class="loading">Loading catalogue…</div></div>
      </article>
      <article class="panel">
        <header class="panel-header"><h3>Place a test order</h3><span class="panel-kicker">POST /api/orders</span></header>
        <form class="form-body" id="order-form">
          <div>
            <label class="field-label" for="product-select">Product</label>
            <select class="field-control" id="product-select" name="product_id" required>
              <option value="">Loading products…</option>
            </select>
          </div>
          <div class="form-row">
            <div>
              <label class="field-label" for="quantity">Quantity</label>
              <input class="field-control" id="quantity" name="quantity" type="number" min="1" value="1" required>
            </div>
            <button class="button button-primary" id="order-button" type="submit" disabled>Place order</button>
          </div>
          <p class="form-feedback" id="order-feedback" role="status" aria-live="polite"></p>
        </form>
      </article>
    </section>

    <section class="content-section panel">
      <header class="panel-header"><h3>Recent sample orders</h3><span class="panel-kicker">GET /api/orders</span></header>
      <div class="order-list" id="order-list"><div class="loading">Loading orders…</div></div>
    </section>`;
}

function networkView() {
  return `
    <section class="hero">
      <span class="eyebrow">02 / NETWORK PLAN</span>
      <h1>Traffic paths, clearly mapped.</h1>
      <p>Host, container and cluster paths for the Kijani Market API. WSL addresses are dynamically assigned.</p>
    </section>
    <div class="section-heading"><div><h2>Service entry points</h2><p>These addresses are for the current local lab.</p></div></div>
    <section class="info-grid">
      <article class="info-card">
        <span class="info-icon"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M4 12h16M12 4a12 12 0 0 1 0 16M12 4a12 12 0 0 0 0 16"/></svg></span>
        <h3>WSL host service</h3><p>Systemd runs the API on the WSL host. Open the dashboard and API from this computer.</p>
        <span class="info-value">localhost:8080</span>
      </article>
      <article class="info-card">
        <span class="info-icon"><svg viewBox="0 0 24 24"><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/><path d="M8 9h8v6H8z"/></svg></span>
        <h3>Docker verification</h3><p>Published image, non-root container and health check. A separate host port avoids the systemd listener.</p>
        <span class="info-value">localhost:18082 → 8080</span>
      </article>
      <article class="info-card">
        <span class="info-icon"><svg viewBox="0 0 24 24"><circle cx="12" cy="5" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/><path d="m11 7-4 9m6-9 4 9M8 18h8"/></svg></span>
        <h3>kind Kubernetes Service</h3><p>The active kind cluster routes requests to the ready application Pod. Docker Desktop Kubernetes is a separate context.</p>
        <span class="info-value">kind-kijani-store · ClusterIP :80</span>
      </article>
    </section>
    <section class="content-section panel">
      <header class="panel-header"><h3>Observed lab network</h3><span class="panel-kicker">WSL2 + kind Kubernetes</span></header>
      <div class="form-body">
        <div class="route-list">
          <div class="route-row"><span>Linux hostname</span><code>INGABO</code></div>
          <div class="route-row"><span>WSL interface</span><code>eth0 · 172.18.96.237/20 · dynamic</code></div>
          <div class="route-row"><span>Default gateway</span><code>172.18.96.1 · dynamic</code></div>
          <div class="route-row"><span>Kubernetes Pod network</span><code>Managed by the active cluster</code></div>
        </div>
        <p class="form-feedback">The WSL address and gateway can change. No static network configuration was applied.</p>
      </div>
    </section>
    <section class="content-section panel">
      <header class="panel-header"><h3>Request path</h3><span class="panel-kicker">HTTP in this local lab</span></header>
      <div class="form-body">
        <div class="route-list">
          <div class="route-row"><span>Browser → host</span><code>localhost:8080</code></div>
          <div class="route-row"><span>Docker host → container</span><code>18082 → 8080/tcp</code></div>
          <div class="route-row"><span>Kubernetes client → Service</span><code>ClusterIP :80 → Pod :8080</code></div>
        </div>
      </div>
    </section>`;
}

function deploymentView() {
  return `
    <section class="hero">
      <span class="eyebrow">03 / API DEPLOYMENT</span>
      <h1>One system, three deployment paths.</h1>
      <p>The same Python service runs under systemd, as a Docker image, and in the local kind Kubernetes cluster.</p>
      <div class="hero-actions">
        <a class="button button-primary" href="/healthz" target="_blank" rel="noreferrer">Open health check ↗</a>
        <a class="button button-secondary" href="/api/products" target="_blank" rel="noreferrer">View API catalogue ↗</a>
      </div>
    </section>
    <div class="section-heading"><div><h2>Deployment status</h2><p>Live API check with verified lab deployment details.</p></div></div>
    <section class="info-grid">
      <article class="info-card">
        <span class="info-icon"><svg viewBox="0 0 24 24"><path d="M4 19V5m0 14h16M7 15l4-4 3 2 5-6"/></svg></span>
        <h3>Linux systemd</h3><p>Least-privilege service account with systemd hardening enabled.</p>
        <span class="info-value" id="deployment-health">Checking health…</span>
      </article>
      <article class="info-card">
        <span class="info-icon"><svg viewBox="0 0 24 24"><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/><path d="M8 9h8v6H8z"/></svg></span>
        <h3>Published container</h3><p>Non-root image with a Docker health check.</p>
        <span class="info-value">mwebazeivan/kijani-store:1.2.1</span>
      </article>
      <article class="info-card">
        <span class="info-icon"><svg viewBox="0 0 24 24"><circle cx="12" cy="5" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/><path d="m11 7-4 9m6-9 4 9M8 18h8"/></svg></span>
        <h3>kind Kubernetes</h3><p>Three Ready cluster nodes; one API replica uses a persistent volume for customer accounts and sessions.</p>
        <span class="info-value">3 nodes · 1 API replica</span>
      </article>
    </section>
    <section class="content-section panel">
      <header class="panel-header"><h3>API endpoints</h3><span class="panel-kicker">Same-origin requests</span></header>
      <div class="form-body">
        <div class="deployment-list">
          <div class="deployment-row"><strong>Health</strong><span><a class="inline-link" href="/healthz" target="_blank" rel="noreferrer">GET /healthz</a> · used by Docker and Kubernetes probes</span></div>
          <div class="deployment-row"><strong>Readiness</strong><span><a class="inline-link" href="/readyz" target="_blank" rel="noreferrer">GET /readyz</a> · Kubernetes readiness probe</span></div>
          <div class="deployment-row"><strong>Registration</strong><span><code>POST /api/auth/register</code> · creates a customer account and session</span></div>
          <div class="deployment-row"><strong>Sign in</strong><span><code>POST /api/auth/login</code> · issues a secure session cookie</span></div>
          <div class="deployment-row"><strong>Products</strong><span><code>GET /api/products</code> · authenticated sample catalogue</span></div>
          <div class="deployment-row"><strong>Orders</strong><span><code>POST /api/orders</code> · authenticated; validates quantity and available stock</span></div>
        </div>
      </div>
    </section>
    <p class="form-feedback">Demo limitation: accounts persist in SQLite; sample inventory and orders are held in memory and reset when the service restarts.</p>`;
}

async function loadOverview() {
  const healthIndicator = appRoot.querySelector("#api-indicator");
  const healthValue = appRoot.querySelector("#api-health");
  const productCount = appRoot.querySelector("#product-count");
  const productList = appRoot.querySelector("#product-list");
  const productSelect = appRoot.querySelector("#product-select");
  const orderCount = appRoot.querySelector("#order-count");
  const orderButton = appRoot.querySelector("#order-button");
  const orderList = appRoot.querySelector("#order-list");
  const form = appRoot.querySelector("#order-form");
  if (!form) return;

  const [healthResult, productResult, orderResult] = await Promise.allSettled([
    requestJson("/healthz"),
    requestJson("/api/products"),
    requestJson("/api/orders"),
  ]);
  if (!form.isConnected) return;

  if (healthResult.status === "fulfilled") {
    healthValue.textContent = "Operational";
    healthIndicator.classList.remove("offline");
    setServiceStatus(true, "Service online");
  } else {
    healthValue.textContent = "Unavailable";
    healthIndicator.classList.add("offline");
    setServiceStatus(false, "Service unavailable");
  }

  if (productResult.status === "fulfilled") {
    const products = Object.entries(productResult.value.products);
    productCount.textContent = String(products.length);
    productList.innerHTML = products.map(([id, product]) => `
      <div class="product-row">
        <div class="product-info">
          <span class="product-icon" aria-hidden="true">${productIcons[id] || "•"}</span>
          <div><div class="product-name">${escapeHtml(product.name)}</div><div class="product-meta">${escapeHtml(id)}</div></div>
        </div>
        <div class="product-price">$${Number(product.price).toFixed(2)}<span class="product-stock">${Number(product.stock)} in stock</span></div>
      </div>`).join("");
    productSelect.innerHTML = products.map(([id, product]) =>
      `<option value="${escapeHtml(id)}">${escapeHtml(product.name)} · $${Number(product.price).toFixed(2)}</option>`
    ).join("");
    orderButton.disabled = products.length === 0;
  } else {
    productList.innerHTML = `<p class="error-banner">Catalogue unavailable: ${escapeHtml(productResult.reason.message)}</p>`;
    productSelect.innerHTML = '<option value="">Catalogue unavailable</option>';
  }

  if (orderResult.status === "fulfilled") {
    const orders = orderResult.value.orders;
    orderCount.textContent = String(orders.length);
    orderList.innerHTML = orders.length
      ? orders.slice().reverse().map((order) => `
          <div class="order-row"><strong>Order #${Number(order.id)} · ${escapeHtml(order.product_id)} × ${Number(order.quantity)}</strong><span>$${Number(order.total).toFixed(2)}</span></div>`
        ).join("")
      : '<div class="empty-state">No orders yet. Place a sample order above to test the API.</div>';
  } else {
    orderList.innerHTML = `<p class="error-banner">Orders unavailable: ${escapeHtml(orderResult.reason.message)}</p>`;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const feedback = form.querySelector("#order-feedback");
    const submit = form.querySelector("#order-button");
    feedback.className = "form-feedback";
    feedback.textContent = "Submitting order…";
    submit.disabled = true;
    try {
      const payload = {
        product_id: productSelect.value,
        quantity: Number(form.querySelector("#quantity").value),
      };
      const result = await requestJson("/api/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      feedback.className = "form-feedback success";
      feedback.textContent = `Order #${result.order.id} accepted · $${Number(result.order.total).toFixed(2)}`;
      await loadOverview();
    } catch (error) {
      feedback.className = "form-feedback error";
      feedback.textContent = error.message;
      submit.disabled = false;
    }
  }, { once: true });
}

async function loadServiceHealth() {
  try {
    await requestJson("/healthz");
    setServiceStatus(true, "Service online");
    const status = document.querySelector("#deployment-health");
    if (status) status.textContent = "Active · /healthz OK";
  } catch {
    setServiceStatus(false, "Service unavailable");
    const status = document.querySelector("#deployment-health");
    if (status) status.textContent = "Health check failed";
  }
}

function navigate() {
  const requested = window.location.hash.slice(1) || "overview";
  const views = {
    overview: ["Overview", overviewView],
    network: ["Network plan", networkView],
    deployment: ["API deployment", deploymentView],
  };
  const [title, render] = views[requested] || views.overview;
  const activeView = views[requested] ? requested : "overview";
  if (!views[requested]) window.history.replaceState(null, "", "#overview");
  breadcrumb.textContent = title;
  appRoot.innerHTML = render();
  document.querySelectorAll(".nav-link").forEach((link) => {
    const active = link.dataset.view === activeView;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  sidebar.classList.remove("open");
  menuButton.setAttribute("aria-expanded", "false");
  if (activeView === "overview") loadOverview();
  else loadServiceHealth();
}

menuButton.addEventListener("click", () => {
  const open = sidebar.classList.toggle("open");
  menuButton.setAttribute("aria-expanded", String(open));
});
logoutButton.addEventListener("click", async () => {
  try {
    await requestJson("/api/auth/logout", { method: "POST" });
    currentUser = null;
    authView("login", "You have signed out.");
  } catch (error) {
    window.alert(`Could not sign out: ${error.message}`);
  }
});
window.addEventListener("hashchange", () => {
  if (currentUser) navigate();
});

async function startDashboard() {
  try {
    const result = await requestJson("/api/auth/me");
    currentUser = result.user;
    showDashboard();
  } catch (error) {
    authView("login", error.status && error.status !== 401
      ? "The service could not validate your session. Please try again."
      : "");
  }
}

startDashboard();
