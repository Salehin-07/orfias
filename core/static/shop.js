(() => {
  const KEY = "orfias_cart";
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
  const save = c => { localStorage.setItem(KEY, JSON.stringify(c)); paint(); };
  const slugOf = url => decodeURIComponent((new URL(url, location.href).pathname.match(/\/product\/([^/]+)/) || [])[1] || "");
  const money = n => "৳" + n.toLocaleString("en-US");
  const amount = n => `<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">৳</span>${n.toLocaleString("en-US")}</bdi></span>`;
  const price = p => p.regular ? `<del>${amount(p.regular)}</del> <ins>${amount(p.price)}</ins>` : amount(p.price);
  let data = {};

  function paint() {
    const cart = load();
    let count = 0, total = 0;
    for (const [s, q] of Object.entries(cart)) if (data[s]) { count += q; total += q * data[s].price; }
    document.querySelectorAll(".cart-contents .count").forEach(e => e.textContent = count);
    document.querySelectorAll(".cart-contents > .amount").forEach(e => e.textContent = money(total));
  }

  function add(slug, qty) {
    const p = data[slug], cart = load();
    if (!p || p.stock < 1) return alert("Sorry, this product is out of stock.");
    cart[slug] = Math.min((cart[slug] || 0) + qty, p.stock);
    save(cart);
    if (confirm(`${p.name} added to your cart.\nGo to checkout?`)) location.href = "/checkout/";
  }

  // Capture phase, so the old WooCommerce handlers never run
  addEventListener("click", e => {
    const t = e.target.closest(".cart-contents, .add_to_cart_button, .single_add_to_cart_button");
    if (!t) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (t.matches(".cart-contents")) return void (location.href = "/checkout/");
    if (t.matches(".add_to_cart_button")) {
      const link = t.getAttribute("href").includes("product/") ? t : t.closest("li.product")?.querySelector('a[href*="product/"]');
      return link && add(slugOf(link.href), 1);
    }
    const qty = t.closest("form")?.querySelector("input.qty");
    add(slugOf(location.href), Math.max(1, parseInt(qty?.value) || 1));
  }, true);

  fetch("/api/catalog/").then(r => r.json()).then(d => {
    data = d;
    document.querySelectorAll("li.product").forEach(li => {
      const p = d[slugOf(li.querySelector('a[href*="product/"]')?.href || "/")];
      const el = li.querySelector(".price");
      if (p && el) el.innerHTML = price(p);
    });
    const p = d[slugOf(location.href)];
    if (p) {
      document.querySelectorAll(".summary p.price").forEach(e => e.innerHTML = price(p));
      document.querySelectorAll(".summary p.stock").forEach(e => {
        e.textContent = p.stock ? `${p.stock} in stock` : "Out of stock";
        e.className = "stock " + (p.stock ? "in-stock" : "out-of-stock");
      });
      document.querySelectorAll("form.cart input.qty").forEach(e => e.max = p.stock);
      document.querySelectorAll(".single_add_to_cart_button").forEach(e => e.disabled = !p.stock);
    }
    paint();
  });
})();
