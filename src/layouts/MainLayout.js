import React, { useState, useEffect } from "react";
import { Outlet, Link, useNavigate, useLocation } from "react-router-dom";
import styles from "./MainLayout.module.css";
import { FaUser, FaShoppingCart, FaHeart, FaCog, FaTruck, FaLock, FaHeadset, FaTag, FaSignOutAlt } from "react-icons/fa";
import logo from "../assets/log.JPG";
import CustomerChatWidget from "../components/chat/CustomerChatWidget";

import { API_BASE } from "../config";
import { getGuestCart, getGuestWishlist } from "../utils/guestCommerce";

const MainLayout = () => {
  const [customer, setCustomer] = useState(null);
  const [cartCount, setCartCount] = useState(0);
  const [wishlistCount, setWishlistCount] = useState(0);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [activeMenu, setActiveMenu] = useState("");
  const [hoveredCategory, setHoveredCategory] = useState("");

  const navigate = useNavigate();
  const location = useLocation();

  // Fetch categories from backend
  useEffect(() => {
    const fetchCategories = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/categories`); 
        const data = await res.json();
        if (Array.isArray(data.categories)) {
          setCategories(data.categories);
        } else if (data.categories && typeof data.categories === "object") {
          // Convert object to array
          const catArray = Object.values(data.categories).map((cat) =>
            typeof cat === "string" ? { name: cat, subCategories: [] } : cat
          );
          setCategories(catArray);
        }
        if (data.categories.length > 0) setHoveredCategory(data.categories[0].name);
      } catch (err) {
        console.error("Error fetching categories:", err);
        setCategories([]);
      }
    };
    fetchCategories();
  }, []);

  // Fetch real brands from products already listed in the catalog —
  // no hardcoded/dummy brand list.
  useEffect(() => {
    const fetchBrands = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/brands`);
        const data = await res.json();
        setBrands(Array.isArray(data.brands) ? data.brands : []);
      } catch (err) {
        console.error("Error fetching brands:", err);
        setBrands([]);
      }
    };
    fetchBrands();
  }, []);

  // Keep the displayed customer synchronized with login/logout and other tabs.
  useEffect(() => {
    const syncCustomer = () => {
      try {
        setCustomer(JSON.parse(localStorage.getItem("customer") || "null"));
      } catch {
        setCustomer(null);
      }
    };
    const protectCustomerPages = () => {
      if (!localStorage.getItem("customer") && window.location.pathname === "/customer-settings") {
        navigate("/login", { replace: true });
      }
    };
    const handleSessionChange = () => {
      syncCustomer();
      protectCustomerPages();
    };

    syncCustomer();
    window.addEventListener("popstate", protectCustomerPages);
    window.addEventListener("storage", handleSessionChange);
    window.addEventListener("citimart:auth-changed", handleSessionChange);
    return () => {
      window.removeEventListener("popstate", protectCustomerPages);
      window.removeEventListener("storage", handleSessionChange);
      window.removeEventListener("citimart:auth-changed", handleSessionChange);
    };
  }, [navigate, location.pathname]);

  useEffect(() => {
    const customerId = customer?.id;
    const token = customer?.token;
    const controller = new AbortController();

    if (!customerId || !token) {
      const refreshGuestCounts = () => {
        setCartCount(getGuestCart().reduce((total, item) => total + Number(item.quantity || 1), 0));
        setWishlistCount(getGuestWishlist().length);
      };
      refreshGuestCounts();
      window.addEventListener("citimart:counts-changed", refreshGuestCounts);
      window.addEventListener("storage", refreshGuestCounts);
      return () => {
        controller.abort();
        window.removeEventListener("citimart:counts-changed", refreshGuestCounts);
        window.removeEventListener("storage", refreshGuestCounts);
      };
    }

    const refreshHeaderCounts = async () => {
      const headers = { Authorization: `Bearer ${token}` };
      try {
        const [cartResponse, wishlistResponse] = await Promise.all([
          fetch(`${API_BASE}/customer/cart/${customerId}`, { headers, signal: controller.signal }),
          fetch(`${API_BASE}/customer/wishlist/${customerId}`, { headers, signal: controller.signal }),
        ]);

        const activeCustomer = JSON.parse(localStorage.getItem("customer") || "null");
        if (controller.signal.aborted || activeCustomer?.id !== customerId) return;

        if (cartResponse.ok) {
          const cartData = await cartResponse.json();
          setCartCount((cartData.items || []).reduce((total, item) => total + Number(item.quantity || 1), 0));
        } else setCartCount(0);

        if (wishlistResponse.ok) {
          const wishlistData = await wishlistResponse.json();
          setWishlistCount((wishlistData.items || wishlistData.product_ids || []).length);
        } else setWishlistCount(0);
      } catch (error) {
        if (error.name !== "AbortError") {
          console.error("Unable to refresh header counts:", error);
          setCartCount(0);
          setWishlistCount(0);
        }
      }
    };

    refreshHeaderCounts();
    window.addEventListener("citimart:counts-changed", refreshHeaderCounts);
    window.addEventListener("focus", refreshHeaderCounts);
    return () => {
      controller.abort();
      window.removeEventListener("citimart:counts-changed", refreshHeaderCounts);
      window.removeEventListener("focus", refreshHeaderCounts);
    };
  }, [customer?.id, customer?.token, location.pathname]);
  const handleLogout = () => {
    ["customer", "customer_id", "token", "role", "userId", "name", "wishlist", "cart"].forEach((key) =>
      localStorage.removeItem(key)
    );
    setCustomer(null);
    setCartCount(0);
    setWishlistCount(0);
    window.dispatchEvent(new Event("citimart:auth-changed"));
    navigate("/login", { replace: true });
  };

  const handleProtectedClick = (path) => {
    navigate(path);
  };

  const handleCategoryClick = (category) => {
    navigate(`/products?category=${category.toLowerCase().replace(/ /g, "-")}`);
  };

  const handleSubcategoryClick = (category, subcategory) => {
    navigate(
      `/products?category=${category.toLowerCase().replace(/ /g, "-")}&subcategory=${subcategory
        .toLowerCase()
        .replace(/ /g, "-")}`
    );
  };

  const handleChildcategoryClick = (category, subcategory, childcategory) => {
    navigate(
      `/products?category=${category.toLowerCase().replace(/ /g, "-")}&subcategory=${subcategory
        .toLowerCase()
        .replace(/ /g, "-")}&childcategory=${childcategory
        .toLowerCase()
        .replace(/ /g, "-")}`
    );
  };

  return (
    <div className={styles.layout}>
      <header className={styles.header}>
        {/* Top Bar */}
        <div className={styles.topBar}>
          <div className={styles.topContainer}>
            {!customer && (
              <Link to="/register-vendor" className={styles.sellerLink}>
                Become a Seller
              </Link>
            )}
            <div className={styles.right}>
              {customer && (
                <span className={styles.greeting} title={customer.name || "Customer"}>
                  Hello, {customer.name?.split(" ")[0] || "Customer"}
                </span>
              )}

              <button className={styles.iconLink} onClick={() => handleProtectedClick("/wishlist")} aria-label="Wishlist">
                <span className={styles.actionIcon}><FaHeart /></span>
                <span className={styles.btnLabel}>Wishlist</span>
                {wishlistCount > 0 && <span className={styles.countBadge}>{wishlistCount > 99 ? "99+" : wishlistCount}</span>}
              </button>
              <button className={styles.iconLink} onClick={() => handleProtectedClick("/cart")} aria-label="Cart">
                <span className={styles.actionIcon}><FaShoppingCart /></span>
                <span className={styles.btnLabel}>Cart</span>
                {cartCount > 0 && <span className={styles.countBadge}>{cartCount > 99 ? "99+" : cartCount}</span>}
              </button>

              {customer ? (
                <>
                  <Link to="/customer-settings" className={styles.settingsIcon} aria-label="Account settings">
                    <FaCog />
                  </Link>
                  <button onClick={handleLogout} className={styles.logoutBtn} aria-label="Logout">
                    <span className={styles.btnLabel}>Logout</span>
                    <span className={styles.btnIconOnly}><FaSignOutAlt /></span>
                  </button>
                </>
              ) : (
                <Link to={`/login?returnTo=${encodeURIComponent(`${location.pathname}${location.search}`)}`} state={{ returnTo: `${location.pathname}${location.search}` }} className={styles.iconLink} aria-label="Login">
                  <span className={styles.actionIcon}><FaUser /></span>
                  <span className={styles.btnLabel}>Login</span>
                </Link>
              )}
            </div>
          </div>
        </div>

        {/* Main Navigation */}
        <nav className={styles.mainNav}>
          <div className={styles.navContainer}>
            <Link to="/" className={styles.logo}>
           
              <img src={logo} alt="CitiMart Logo" className={styles.logoImage} />
             <div className={styles.logoText}>Value for Money Re-Defined</div>
            </Link>

            <div className={styles.navLinks}>
              {/* Categories */}
              <div
                className={styles.megaMenuWrapper}
                onMouseEnter={() => setActiveMenu("categories")}
                onMouseLeave={() => {
                  setActiveMenu("");
                  setHoveredCategory(categories.length > 0 ? categories[0].name : "");
                }}
              >
                <span className={styles.menuTitle}>Categories &#9662;</span>

                {activeMenu === "categories" && (
                  <div className={`${styles.dropdownMenu} ${styles.show}`}>
                    {/* LEFT COLUMN: MAIN CATEGORIES */}
                    <div className={styles.categoryList}>
                      {categories.map((cat) => (
                        <div
                          key={cat.name}
                          className={`${styles.categoryItem} ${hoveredCategory === cat.name ? styles.active : ""}`}
                          onMouseEnter={() => setHoveredCategory(cat.name)}
                          onClick={() => handleCategoryClick(cat.name)}
                          style={{ cursor: "pointer" }}
                        >
                          {cat.name}
                        </div>
                      ))}
                    </div>

                    {/* MIDDLE COLUMN: SUBCATEGORIES */}
                    <div className={styles.subcategoryList}>
                      <h4>{hoveredCategory}</h4>
                      {categories
                        .find((c) => c.name === hoveredCategory)
                        ?.subCategories.map((sub) => (
                          <div
                            key={sub.name}
                            className={styles.subCategoryBlock}
                            style={{ cursor: "pointer" }}
                            onClick={() => handleSubcategoryClick(hoveredCategory, sub.name)}
                          >
                            <strong>{sub.name}</strong>
                            <div className={styles.subLinks}>
                              {sub.childCategories?.map((child) => (
                                <div
                                  key={child}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleChildcategoryClick(hoveredCategory, sub.name, child);
                                  }}
                                  style={{ cursor: "pointer" }}
                                >
                                  {child}
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Brands */}
              <div
                className={styles.megaMenuWrapper}
                onMouseEnter={() => setActiveMenu("brands")}
                onMouseLeave={() => setActiveMenu("")}
              >
                <span className={styles.menuTitle}>Brands &#9662;</span>
                {activeMenu === "brands" && (
                  <div className={`${styles.dropdownMenu} ${styles.show} ${styles.brandDropdown}`}>
                    <div className={styles.brandHeader}>
                      <span className={styles.brandHeaderTitle}>Shop by Brand</span>
                      <span className={styles.brandHeaderCount}>{brands.length} brand{brands.length !== 1 ? "s" : ""}</span>
                    </div>
                    {brands.length === 0 ? (
                      <p className={styles.brandEmpty}>No brands listed yet.</p>
                    ) : (
                      <div className={styles.brandGrid}>
                        {brands.map((brand) => (
                          <Link
                            key={brand}
                            to={`/products?brand=${encodeURIComponent(brand)}`}
                            className={styles.brandChip}
                          >
                            <span className={styles.brandChipInitial}>{brand.charAt(0).toUpperCase()}</span>
                            <span className={styles.brandChipName}>{brand}</span>
                          </Link>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            <div className={styles.search}>
              <input type="text" placeholder="Search for products, brands and more" />
            </div>
          </div>
        </nav>
      </header>

      <main className={styles.main}>
        <Outlet />
      </main>

      <CustomerChatWidget />

      {/* Footer */}
      <footer className={styles.footer}>
        <div className={styles.footerBenefits} aria-label="Shopping benefits">
          {[
            { icon: <FaTruck />, title: "Free Delivery", sub: "On orders above ₹500" },
            { icon: <FaLock />, title: "Secure Payments", sub: "100% safe & encrypted" },
            { icon: <FaHeadset />, title: "24/7 Support", sub: "We're always here" },
            { icon: <FaTag />, title: "Best Prices", sub: "Guaranteed value" },
          ].map((benefit) => (
            <div className={styles.footerBenefit} key={benefit.title}>
              <span className={styles.footerBenefitIcon}>{benefit.icon}</span>
              <div>
                <strong>{benefit.title}</strong>
                <p>{benefit.sub}</p>
              </div>
            </div>
          ))}
        </div>
        <div className={styles.container}>
          <div className={styles.footerContent}>
            <div className={styles.footerSection}>
              <h3>ONLINE SHOPPING</h3>
              {categories.map((cat) => (
                <Link key={cat.name} to={`/products?category=${cat.name.toLowerCase().replace(/ /g, "-")}`}>
                  {cat.name}
                </Link>
              ))}
            </div>

            <div className={styles.footerSection}>
              <h3>CUSTOMER POLICIES</h3>
              <Link to="/contact">Contact Us</Link>
              <Link to="/faq">FAQ</Link>
              <Link to="/terms">Terms of Use</Link>
              <Link to="/privacy">Privacy Policy</Link>
            </div>

            <div className={styles.footerSection}>
              <h3>SOCIAL</h3>
              <a href="https://facebook.com" target="_blank" rel="noreferrer">
                Facebook
              </a>
              <a href="https://twitter.com" target="_blank" rel="noreferrer">
                Twitter
              </a>
              <a href="https://instagram.com" target="_blank" rel="noreferrer">
                Instagram
              </a>
              <a href="https://youtube.com" target="_blank" rel="noreferrer">
                YouTube
              </a>
            </div>

            <div className={`${styles.footerSection} ${styles.storeLocation}`}>
              <h3>STORE LOCATION</h3>
              <div className={styles.address}>
                <p>
                  1, Humayun Place, 3A Bertram Street, Esplanade, Dharmatala, Kolkata, West Bengal 700087
                </p>
              </div>
              <div className={styles.mapContainer}>
                <iframe
                  title="CitiMart Store Location"
                  src="https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3683.103256802933!2d88.357253!3d22.572646!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x3a0277b41b1b1b1b%3A0x1234567890abcdef!2sEsplanade%2C%20Kolkata!5e0!3m2!1sen!2sin!4v1710000000000"
                  width="100%"
                  height="120"
                  style={{ border: 0 }}
                  allowFullScreen=""
                  loading="lazy"
                  referrerPolicy="no-referrer-when-downgrade"
                ></iframe>
              </div>
            </div>
          </div>
          <div className={styles.copyright}>
            &copy; 2025 CITIMART. All rights reserved.
            <br />
            A unit of LOURDES TEXTILE PVT. LTD.
          </div>
        </div>
      </footer>
    </div>
  );
};

export default MainLayout;
