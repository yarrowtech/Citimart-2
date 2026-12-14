# tests/test_subuser_products.py
import json

import jwt
from bson import ObjectId
from werkzeug.security import generate_password_hash

from config import JWT_SECRET_KEY
from database import vendors_collection, products_collection, subusers_collection, users_collection


def _seed_vendor(approved_categories=None):
    return vendors_collection.insert_one({
        "fullName": "Vendor", "email": "vendor-scope@test.com",
        "password": generate_password_hash("x"), "status": "approved",
        "approved_categories": approved_categories or ["Clothing"],
        "approved_subcategories": {}, "approved_childcategories": {},
    }).inserted_id


def _admin_headers(client, email="admin@test.com"):
    users_collection.insert_one({
        "name": "Admin", "email": email,
        "password": generate_password_hash("adminpass"), "role": "admin",
    })
    token = client.post("/auth/login/admin", json={"email": email, "password": "adminpass"}).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _create_vendor_subuser_direct(vendor_id, permissions=None, email="productstaff@test.com"):
    """Insert an active subuser directly (bypassing the invite/setup email
    flow) scoped to the given vendor, and return a ready-to-use auth header."""
    subuser_id = subusers_collection.insert_one({
        "email": email, "parentType": "Vendor", "parentId": str(vendor_id),
        "role": "Product Manager", "permissions": permissions or {"products": True},
        "status": "active", "passwordHash": generate_password_hash("subpass"),
    }).inserted_id
    token = jwt.encode({"sub": str(subuser_id), "role": "Product Manager"}, JWT_SECRET_KEY, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}, str(subuser_id)


class TestAdminSubuserCreationIsGated:
    """Creating a subuser scoped to a vendor grants real power over that
    vendor's catalog, so — unlike the other parent types — it can't be left
    open to anyone who finds the endpoint."""

    def test_create_vendor_subuser_without_admin_token_rejected(self, client):
        vendor_id = _seed_vendor()
        res = client.post("/admin/subusers", json={
            "email": "attacker@test.com", "parentType": "Vendor", "parentId": str(vendor_id),
            "role": "Product Manager", "permissions": {"products": True},
        })
        assert res.status_code == 401

    def test_create_vendor_subuser_with_admin_token_succeeds(self, client):
        vendor_id = _seed_vendor()
        headers = _admin_headers(client)
        res = client.post("/admin/subusers", json={
            "email": "staff@test.com", "parentType": "Vendor", "parentId": str(vendor_id),
            "role": "Product Manager", "permissions": {"products": True},
        }, headers=headers)
        assert res.status_code == 201
        assert res.get_json()["subuser"]["parentType"] == "Vendor"

    def test_create_vendor_subuser_with_nonexistent_vendor_rejected(self, client):
        headers = _admin_headers(client)
        res = client.post("/admin/subusers", json={
            "email": "staff2@test.com", "parentType": "Vendor", "parentId": "000000000000000000000000",
            "role": "Product Manager", "permissions": {"products": True},
        }, headers=headers)
        assert res.status_code == 404

    def test_other_parent_types_unaffected_by_the_new_gate(self, client):
        # Marketing/HeadOffice/etc. keep their existing (unauthenticated) behavior —
        # this feature only tightens the newly-dangerous Vendor type.
        res = client.post("/admin/subusers", json={
            "email": "marketer@test.com", "parentType": "Marketing", "role": "Marketing Manager",
        })
        assert res.status_code == 201

    def test_update_retargeting_subuser_to_vendor_requires_admin_token(self, client):
        subuser_id = subusers_collection.insert_one({
            "email": "x@test.com", "parentType": "Marketing", "role": "Marketing Manager",
            "permissions": {}, "status": "active",
        }).inserted_id
        vendor_id = _seed_vendor()
        res = client.put(f"/admin/subusers/{subuser_id}", json={
            "parentType": "Vendor", "parentId": str(vendor_id),
        })
        assert res.status_code == 401

    def test_update_existing_vendor_subuser_requires_admin_token(self, client):
        vendor_id = _seed_vendor()
        _, subuser_id = _create_vendor_subuser_direct(vendor_id)
        res = client.put(f"/admin/subusers/{subuser_id}", json={"email": "changed@test.com"})
        assert res.status_code == 401


class TestSubuserProductPermissionGating:
    def test_no_token_rejected(self, client):
        res = client.get("/subuser/products")
        assert res.status_code == 401

    def test_missing_products_permission_rejected(self, client):
        vendor_id = _seed_vendor()
        headers, _ = _create_vendor_subuser_direct(vendor_id, permissions={"products": False})
        res = client.get("/subuser/products", headers=headers)
        assert res.status_code == 403

    def test_non_vendor_scoped_subuser_rejected_even_with_products_permission(self, client):
        subuser_id = subusers_collection.insert_one({
            "email": "y@test.com", "parentType": "Marketing", "role": "x",
            "permissions": {"products": True}, "status": "active",
        }).inserted_id
        token = jwt.encode({"sub": str(subuser_id), "role": "x"}, JWT_SECRET_KEY, algorithm="HS256")
        res = client.get("/subuser/products", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 403


class TestSubuserProductsMeta:
    def test_meta_returns_vendors_approved_categories(self, client):
        vendor_id = _seed_vendor(approved_categories=["Clothing", "Footwear"])
        headers, _ = _create_vendor_subuser_direct(vendor_id)
        res = client.get("/subuser/products/meta", headers=headers)
        assert res.status_code == 200
        data = res.get_json()
        assert set(data["approved_categories"]) == {"Clothing", "Footwear"}


class TestSubuserProductManagerCanManageCategories:
    """A Product Manager subuser only holds the 'products' permission, but
    needs to add the category tree entries their products go into — the same
    /subuser/categories tool merchandise-permission subusers already use."""

    def test_products_permission_alone_can_list_and_create_categories(self, client):
        vendor_id = _seed_vendor()
        headers, _ = _create_vendor_subuser_direct(vendor_id)
        res = client.get("/subuser/categories", headers=headers)
        assert res.status_code == 200

        res = client.post("/subuser/categories", json={
            "category": "Subuser Created Category", "subcategories": [],
        }, headers=headers)
        assert res.status_code in (200, 201)

    def test_neither_permission_still_rejected(self, client):
        vendor_id = _seed_vendor()
        headers, _ = _create_vendor_subuser_direct(vendor_id, permissions={"products": False})
        res = client.get("/subuser/categories", headers=headers)
        assert res.status_code == 403


class TestSubuserProductCrud:
    def test_add_list_update_delete_full_cycle(self, client):
        vendor_id = _seed_vendor(approved_categories=["Clothing"])
        headers, _ = _create_vendor_subuser_direct(vendor_id)

        add_res = client.post("/subuser/products", data={
            "name": "Subuser Shirt", "brand": "Acme", "price": "599",
            "category": "Clothing", "subcategory": "", "childcategory": "",
            "specifications": "[]",
            "variants": json.dumps([{"colorHex": "#FF0000", "colorName": "Red", "size": "M", "stock": 5}]),
        }, headers=headers)
        assert add_res.status_code == 201
        product_id = add_res.get_json()["product_id"]

        product = products_collection.find_one({"_id": ObjectId(product_id)})
        assert product["vendor_id"] == str(vendor_id)
        assert product["variants"][0]["sku"]

        list_res = client.get("/subuser/products", headers=headers)
        assert list_res.status_code == 200
        names = [p["name"] for p in list_res.get_json()["products"]]
        assert "Subuser Shirt" in names

        update_res = client.put(f"/subuser/products/{product_id}", data={
            "name": "Subuser Shirt v2", "price": "699", "category": "Clothing",
        }, headers=headers)
        assert update_res.status_code == 200
        assert products_collection.find_one({"_id": ObjectId(product_id)})["name"] == "Subuser Shirt v2"

        delete_res = client.delete(f"/subuser/products/{product_id}", headers=headers)
        assert delete_res.status_code == 200
        assert products_collection.find_one({"_id": ObjectId(product_id)}) is None

    def test_add_product_in_unapproved_category_rejected(self, client):
        vendor_id = _seed_vendor(approved_categories=["Electronics"])
        headers, _ = _create_vendor_subuser_direct(vendor_id)
        res = client.post("/subuser/products", data={
            "name": "Sneaky Shirt", "brand": "Acme", "price": "499",
            "category": "Clothing", "specifications": "[]", "variants": "[]",
        }, headers=headers)
        assert res.status_code == 403

    def test_subuser_cannot_edit_another_vendors_product(self, client):
        vendor_a = _seed_vendor(approved_categories=["Clothing"])
        vendor_b = _seed_vendor(approved_categories=["Clothing"])
        other_product_id = products_collection.insert_one({
            "name": "Vendor B's Product", "vendor_id": str(vendor_b),
            "category": "Clothing", "status": "pending",
        }).inserted_id

        headers_a, _ = _create_vendor_subuser_direct(vendor_a, email="staffA@test.com")
        res = client.put(f"/subuser/products/{other_product_id}", data={
            "name": "Hijacked", "category": "Clothing",
        }, headers=headers_a)
        assert res.status_code == 404  # same "not found or no permission" as the real vendor route

        delete_res = client.delete(f"/subuser/products/{other_product_id}", headers=headers_a)
        assert delete_res.status_code in (403, 404)

        # Untouched
        assert products_collection.find_one({"_id": other_product_id})["name"] == "Vendor B's Product"

    def test_inactive_subuser_rejected(self, client):
        vendor_id = _seed_vendor()
        subuser_id = subusers_collection.insert_one({
            "email": "pending@test.com", "parentType": "Vendor", "parentId": str(vendor_id),
            "role": "Product Manager", "permissions": {"products": True}, "status": "pending",
        }).inserted_id
        token = jwt.encode({"sub": str(subuser_id), "role": "Product Manager"}, JWT_SECRET_KEY, algorithm="HS256")
        res = client.get("/subuser/products", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 403
