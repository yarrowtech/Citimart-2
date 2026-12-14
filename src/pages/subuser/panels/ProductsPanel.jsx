import React, { useEffect, useState, useCallback, useMemo } from "react";
import { API_BASE } from "../../../config";
import s from "../SubuserShared.module.css";
import CategoriesPanel from "./CategoriesPanel";

const SUB_TABS = [
  { key: "catalog", label: "Products" },
  { key: "categories", label: "Categories" },
];

const BLANK_VARIANT = () => ({ colorName: "", colorHex: "#000000", size: "", stock: "", sku: "" });

const BLANK_FORM = () => ({
  name: "", brand: "", price: "", discount: "", description: "",
  category: "", subcategory: "", childcategory: "", variants: [],
});

const CatalogTab = ({ token }) => {
  const [products, setProducts] = useState([]);
  const [meta, setMeta] = useState({ approved_categories: [], approved_subcategories: {}, approved_childcategories: {} });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(BLANK_FORM());
  const [variantInput, setVariantInput] = useState(BLANK_VARIANT());
  const [saving, setSaving] = useState(false);

  const authHeader = useMemo(() => ({ Authorization: `Bearer ${token}` }), [token]);

  const fetchAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [prodRes, metaRes] = await Promise.all([
        fetch(`${API_BASE}/subuser/products`, { headers: authHeader }),
        fetch(`${API_BASE}/subuser/products/meta`, { headers: authHeader }),
      ]);
      const prodData = await prodRes.json();
      const metaData = await metaRes.json();
      if (!prodRes.ok) throw new Error(prodData.error || "Failed to load products");
      if (!metaRes.ok) throw new Error(metaData.error || "Failed to load category options");
      setProducts(prodData.products || []);
      setMeta(metaData);
    } catch (err) {
      setError(err.message || "Failed to load");
    } finally {
      setLoading(false);
    }
  }, [authHeader]);

  useEffect(() => { fetchAll(); }, [fetchAll]);

  const subcategoryOptions = meta.approved_subcategories?.[form.category] || [];
  const childcategoryOptions = meta.approved_childcategories?.[form.subcategory] || [];

  const openAddForm = () => {
    setEditingId(null);
    setForm(BLANK_FORM());
    setVariantInput(BLANK_VARIANT());
    setShowForm(true);
  };

  const openEditForm = (product) => {
    setEditingId(product._id);
    setForm({
      name: product.name || "", brand: product.brand || "", price: product.price || "",
      discount: product.discount || "", description: product.description || "",
      category: product.category || "", subcategory: product.subcategory || "",
      childcategory: product.childcategory || "", variants: product.variants || [],
    });
    setVariantInput(BLANK_VARIANT());
    setShowForm(true);
  };

  const addVariant = () => {
    if (!variantInput.colorHex || !variantInput.size || variantInput.stock === "") return;
    setForm((p) => ({ ...p, variants: [...p.variants, { ...variantInput }] }));
    setVariantInput(BLANK_VARIANT());
  };
  const removeVariant = (i) => setForm((p) => ({ ...p, variants: p.variants.filter((_, j) => j !== i) }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("name", form.name);
      fd.append("brand", form.brand);
      fd.append("price", form.price);
      fd.append("discount", form.discount);
      fd.append("description", form.description);
      fd.append("category", form.category);
      fd.append("subcategory", form.subcategory);
      fd.append("childcategory", form.childcategory);
      fd.append("specifications", "[]");
      fd.append("variants", JSON.stringify(form.variants.map((v) => ({ ...v, stock: Number(v.stock) || 0 }))));

      const url = editingId ? `${API_BASE}/subuser/products/${editingId}` : `${API_BASE}/subuser/products`;
      const res = await fetch(url, { method: editingId ? "PUT" : "POST", headers: authHeader, body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Save failed");
      setShowForm(false);
      await fetchAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Delete this product?")) return;
    try {
      const res = await fetch(`${API_BASE}/subuser/products/${id}`, { method: "DELETE", headers: authHeader });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.error || "Delete failed");
      }
      await fetchAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const filtered = products.filter((p) =>
    !search || p.name?.toLowerCase().includes(search.toLowerCase()) || p.brand?.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className={s.panel}>
      <div className={s.panelHeader}>
        <div>
          <h2 className={s.panelTitle}>Products</h2>
          <p className={s.panelSubtitle}>Add, edit, and manage this vendor's catalog, including variants.</p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <input
            className={s.input}
            placeholder="Search products…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ maxWidth: 220 }}
          />
          <button className={s.btnPrimary} onClick={openAddForm}>+ Add Product</button>
        </div>
      </div>

      {error && <div className={s.errorState}>{error}</div>}

      {loading ? (
        <div className={s.loadingState}>Loading products…</div>
      ) : filtered.length === 0 ? (
        <div className={s.emptyState}><span className={s.emptyIcon}>📦</span>No products found.</div>
      ) : (
        <div className={s.tableWrap}>
          <table className={s.table}>
            <thead>
              <tr>
                <th>Product</th><th>Category</th><th>Price</th><th>Variants</th><th>Status</th><th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((p) => (
                <tr key={p._id}>
                  <td>{p.name}<div style={{ fontSize: 11.5, color: "#9ca3af" }}>{p.brand}</div></td>
                  <td>{[p.category, p.subcategory, p.childcategory].filter(Boolean).join(" / ")}</td>
                  <td>₹{p.price}</td>
                  <td>{(p.variants || []).length}</td>
                  <td>
                    <span className={`${s.badge} ${p.status === "approved" ? s.badgeGreen : p.status === "rejected" ? s.badgeRed : s.badgeAmber}`}>
                      {p.status || "pending"}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: 8 }}>
                      <button className={s.btnSecondary} onClick={() => openEditForm(p)}>Edit</button>
                      <button className={s.btnDanger} onClick={() => handleDelete(p._id)}>Delete</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showForm && (
        <>
          <div className={s.modalBackdrop} onClick={() => setShowForm(false)} />
          <div className={s.modalCard}>
            <div className={s.modalHeader}>
              <h3>{editingId ? "Edit Product" : "Add Product"}</h3>
              <button className={s.modalClose} onClick={() => setShowForm(false)}>×</button>
            </div>
            <form onSubmit={handleSubmit} className={s.modalBody}>
              <div className={s.formGrid}>
                <div className={s.formGroup}>
                  <label>Name</label>
                  <input className={s.input} required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                </div>
                <div className={s.formGroup}>
                  <label>Brand</label>
                  <input className={s.input} value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })} />
                </div>
                <div className={s.formGroup}>
                  <label>Price</label>
                  <input className={s.input} type="number" required value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />
                </div>
                <div className={s.formGroup}>
                  <label>Discount %</label>
                  <input className={s.input} type="number" value={form.discount} onChange={(e) => setForm({ ...form, discount: e.target.value })} />
                </div>
                <div className={s.formGroup}>
                  <label>Category</label>
                  <select className={s.select} required value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value, subcategory: "", childcategory: "" })}>
                    <option value="">Select category</option>
                    {(meta.approved_categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                <div className={s.formGroup}>
                  <label>Subcategory</label>
                  <select className={s.select} value={form.subcategory} disabled={!subcategoryOptions.length}
                    onChange={(e) => setForm({ ...form, subcategory: e.target.value, childcategory: "" })}>
                    <option value="">Select subcategory</option>
                    {subcategoryOptions.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                <div className={s.formGroup}>
                  <label>Child category</label>
                  <select className={s.select} value={form.childcategory} disabled={!childcategoryOptions.length}
                    onChange={(e) => setForm({ ...form, childcategory: e.target.value })}>
                    <option value="">Select child category</option>
                    {childcategoryOptions.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
              </div>

              <div className={s.formGroup}>
                <label>Description</label>
                <textarea className={s.textarea} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>

              <div className={s.formGroup}>
                <label>Variants</label>
                {form.variants.map((v, i) => (
                  <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "8px 10px", background: "#f9fafb", borderRadius: 10, marginBottom: 6 }}>
                    <div style={{ width: 18, height: 18, borderRadius: "50%", background: v.colorHex, border: "1px solid #d1d5db", flexShrink: 0 }} />
                    <span style={{ fontSize: 12.5, flex: 1 }}>{v.colorName || v.colorHex} · {v.size} · stock {v.stock}{v.sku ? ` · ${v.sku}` : ""}</span>
                    <button type="button" className={s.btnDanger} onClick={() => removeVariant(i)}>Remove</button>
                  </div>
                ))}
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                  <input className={s.input} placeholder="Color name" style={{ width: 120 }}
                    value={variantInput.colorName} onChange={(e) => setVariantInput({ ...variantInput, colorName: e.target.value })} />
                  <input className={s.input} type="color" style={{ width: 48, padding: 4 }}
                    value={variantInput.colorHex} onChange={(e) => setVariantInput({ ...variantInput, colorHex: e.target.value })} />
                  <input className={s.input} placeholder="Size" style={{ width: 70 }}
                    value={variantInput.size} onChange={(e) => setVariantInput({ ...variantInput, size: e.target.value })} />
                  <input className={s.input} type="number" placeholder="Stock" style={{ width: 80 }}
                    value={variantInput.stock} onChange={(e) => setVariantInput({ ...variantInput, stock: e.target.value })} />
                  <input className={s.input} placeholder="SKU (optional)" style={{ width: 130 }}
                    value={variantInput.sku} onChange={(e) => setVariantInput({ ...variantInput, sku: e.target.value })} />
                  <button type="button" className={s.btnSecondary} onClick={addVariant}>+ Add Variant</button>
                </div>
              </div>

              <button type="submit" className={s.btnPrimary} disabled={saving}>
                {saving ? "Saving…" : editingId ? "Save Changes" : "Add Product"}
              </button>
            </form>
          </div>
        </>
      )}
    </div>
  );
};

const ProductsPanel = ({ token }) => {
  const [subTab, setSubTab] = useState("catalog");

  return (
    <div className={s.panel}>
      <div style={{ display: "flex", gap: 6 }}>
        {SUB_TABS.map((t) => (
          <button
            key={t.key}
            className={subTab === t.key ? s.btnPrimary : s.btnSecondary}
            onClick={() => setSubTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {subTab === "catalog" && <CatalogTab token={token} />}
      {subTab === "categories" && <CategoriesPanel token={token} />}
    </div>
  );
};

export default ProductsPanel;
