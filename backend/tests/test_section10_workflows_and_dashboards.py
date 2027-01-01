import pytest


@pytest.mark.django_db
def test_configurable_workflows_and_isolation(client_a, client_b):
    wf = client_a.post("/api/v1/workflows", {
        "name": "Import Approval Chain",
        "module": "imports",
        "trigger_event": "import_request.submitted",
        "amount_threshold": "50000.00",
        "required_documents": ["proforma_invoice", "import_permit"],
        "stages": [
            {"order": 1, "name": "Dept Manager", "role": "export_manager", "deadline_hours": 24},
            {"order": 2, "name": "Finance Review", "role": "accounts_officer", "deadline_hours": 24},
            {"order": 3, "name": "Company Admin", "role": "company_admin", "min_amount": "50000.00"},
        ],
    }, format="json")
    assert wf.status_code == 201
    assert len(wf.data["stages"]) == 3

    # Cross-company isolation
    assert client_b.get(f"/api/v1/workflows/{wf.data['id']}").status_code == 404


@pytest.mark.django_db
def test_integrations_never_fake_success(client_a):
    integ = client_a.post("/api/v1/integrations", {
        "category": "customs",
        "provider_name": "National Single Window",
        "notes": "Pending API credentials and agreement",
    }, format="json")
    assert integ.status_code == 201
    assert integ.data["status"] == "not_configured"
    assert integ.data["is_enabled"] is False


@pytest.mark.django_db
def test_role_specific_dashboards(client_a):
    for role in ("company_admin", "import_manager", "export_manager", "logistics_manager", "finance_manager"):
        res = client_a.get(f"/api/v1/dashboards/{role}")
        assert res.status_code == 200
        assert res.data["role"] == role

    assert client_a.get("/api/v1/dashboards/nonexistent_role").status_code == 404
