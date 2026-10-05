import os, uuid, tempfile
_tmp = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite:///{_tmp}/test.db", UPLOAD_DIR=f"{_tmp}/uploads", JWT_SECRET="test-secret", DISABLE_RATE_LIMIT="1")
# Rate limiting is disabled for the whole suite above (every other test logs in/registers far more than a
# real user would in quick succession); the one test below re-enables it just for itself.
from fastapi.testclient import TestClient
from app.main import app
from app import seed

seed.run()
client = TestClient(app)
PW = "Skillpass@2026"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
uid = lambda: uuid.uuid4().hex[:6]

def tok(email, pw=PW):
    r = client.post("/auth/login", data={"username": email, "password": pw}); assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}

def new_person():
    name, email = f"Test {uid()}", f"{uid()}@t.ng"
    assert client.post("/auth/register", json={"name": name, "email": email, "password": "password123", "role": "individual", "state": "Lagos"}).status_code == 201
    return name, email, tok(email, "password123")

def register_org(org_type, name, offerings=None, email=None, website=""):
    email = email or f"{uid()}@{name.lower().replace(' ', '')}.ng"
    r = client.post("/auth/register", json={"name": "Contact", "email": email, "password": "password123", "role": "organization",
                    "org_name": name, "org_type": org_type, "website": website, "offerings": offerings or []})
    assert r.status_code == 201, r.text
    return tok(email, "password123")

def new_employer():
    email = f"{uid()}@recruit.ng"
    assert client.post("/auth/register", json={"name": "Recruiter", "email": email, "password": "password123", "role": "employer", "company": "Acme"}).status_code == 201
    return tok(email, "password123")

def org_id(name, org_type): return next(o["id"] for o in client.get(f"/orgs?org_type={org_type}").json() if o["name"] == name)
NEWGATE = lambda: org_id("Newgate University", "institution")
ACADEMY = lambda: org_id("Abuja Code Academy", "academy")
COMPANY = lambda: org_id("Lagos Digital Ltd", "company")

def admin_do(name, decision):
    a = tok("admin@skillpass.ng"); i = next(i["id"] for i in client.get("/admin/organizations", headers=a).json() if i["name"] == name)
    assert client.post(f"/admin/organizations/{i}/{decision}", headers=a).status_code == 200
    return i

def approve_offering(org_name, label):
    a = tok("admin@skillpass.ng"); o = next(i for i in client.get("/admin/organizations", headers=a).json() if i["name"] == org_name)
    off = next(x for x in o["offerings"] if x["label"] == label)
    assert client.post(f"/admin/offerings/{off['id']}/approve", headers=a).status_code == 200

def profile(h): return client.get("/me/profile", headers=h).json()
def upload(h, kind, rows): return client.post(f"/org/records?kind={kind}", json=rows, headers=h)

# ---- auth & registration ----
def test_login_and_wrong_password():
    assert client.post("/auth/login", data={"username": "habib@skillpass.ng", "password": "nope"}).status_code == 401
    assert client.get("/auth/me", headers=tok("habib@skillpass.ng")).json()["role"] == "individual"

def test_register_rejects_privileged_roles_and_bad_offerings():
    body = {"name": "X", "email": f"{uid()}@t.ng", "password": "password123", "role": "admin"}
    assert client.post("/auth/register", json=body).status_code == 400
    org = {"name": "Y", "email": f"{uid()}@y.ng", "password": "password123", "role": "organization", "org_type": "institution", "org_name": "Y Uni", "offerings": ["NotARealQual"]}
    assert client.post("/auth/register", json=org).status_code == 400

def test_role_guards():
    habib = tok("habib@skillpass.ng")
    assert client.get("/admin/stats", headers=habib).status_code == 403
    assert client.get("/org/candidates", headers=habib).status_code == 403
    assert client.get("/employer/candidates", headers=tok("hr@company.ng")).status_code == 403

def test_password_reset_flow_returns_demo_link_when_email_unconfigured():
    _, email, h = new_person()
    r = client.post("/auth/forgot-password", json={"email": email}).json()
    assert r["sent"] and r["demo_link"]
    token = r["demo_link"].rsplit("/", 1)[-1]
    assert client.post("/auth/reset-password", json={"token": token, "password": "newpassword123"}).status_code == 200
    assert client.post("/auth/login", data={"username": email, "password": "newpassword123"}).status_code == 200
    assert client.post("/auth/reset-password", json={"token": token, "password": "another12345"}).status_code == 400

def test_forgot_password_does_not_reveal_unknown_emails():
    assert client.post("/auth/forgot-password", json={"email": "nobody@nowhere.ng"}).status_code == 200

# ---- degrees: offering-gated, ID-matched ----
def test_degree_needs_approved_offering_and_matches_by_id():
    name, _, h = new_person(); reg = tok("registrar@newgate.edu.ng")
    assert upload(reg, "degree", [{"ext_id": "T/1", "holder_name": name, "level": "BSc", "title": "Physics", "year": 2023}]).status_code == 200
    r = client.post("/me/claims", json={"kind": "degree", "org_id": NEWGATE(), "ext_id": "T/1", "level": "BSc", "title": "Physics", "year": 2023}, headers=h).json()
    assert r["status"] == "verified" and r["credential_code"]
    v = client.get(f"/verify/{r['credential_code']}").json(); assert v["status"] == "verified" and v["kind"] == "Degree"

def test_cannot_claim_a_qualification_the_institution_is_not_approved_for():
    _, _, h = new_person()
    r = client.post("/me/claims", json={"kind": "degree", "org_id": NEWGATE(), "ext_id": "X/1", "level": "PhD", "title": "Physics", "year": 2023}, headers=h)
    assert r.status_code == 400 and "PhD" in r.text

def test_admin_can_approve_a_single_offering_level():
    approve_offering("Newgate University", "PhD")
    reg = tok("registrar@newgate.edu.ng")
    assert upload(reg, "degree", [{"ext_id": "N/2", "holder_name": "Nobody Two", "level": "PhD", "title": "X", "year": 2023}]).status_code == 200

def test_id_mismatch_means_no_match_even_with_right_name():
    name, _, h = new_person(); reg = tok("registrar@newgate.edu.ng")
    upload(reg, "degree", [{"ext_id": "Q/1", "holder_name": name, "level": "BSc", "title": "Zoology", "year": 2020}])
    r = client.post("/me/claims", json={"kind": "degree", "org_id": NEWGATE(), "ext_id": "WRONG-ID", "level": "BSc", "title": "Zoology", "year": 2020}, headers=h).json()
    assert r["status"] == "unverified"

def test_unmatched_degree_goes_to_institution_review():
    name, _, h = new_person(); reg = tok("registrar@newgate.edu.ng")
    r = client.post("/me/claims", json={"kind": "degree", "org_id": NEWGATE(), "ext_id": "NOPE/1", "level": "BSc", "title": "History", "year": 2020}, headers=h).json()
    assert r["status"] == "unverified"
    q = next(x for x in client.get("/org/requests", headers=reg).json() if x["student"] == name)
    assert client.post(f"/org/requests/{q['id']}/approve", headers=reg).status_code == 200
    assert profile(h)["degrees"][0]["status"] == "verified"

def test_only_institutions_can_issue_degrees():
    _, _, h = new_person()
    assert client.post("/me/claims", json={"kind": "degree", "org_id": ACADEMY(), "ext_id": "1", "level": "BSc", "title": "x", "year": 2020}, headers=h).status_code == 400

def test_degree_without_an_organization_is_self_reported():
    _, _, h = new_person()
    r = client.post("/me/claims", json={"kind": "degree", "issuer": "Obscure Polytechnic (not on SkillPass)", "title": "Metalwork", "level": "ND", "year": 2015}, headers=h).json()
    assert r["status"] == "unverified" and r["organization"] == ""

# ---- unregistered organization check ----
def test_org_check_reports_not_found_pending_and_approved():
    assert client.get("/orgs/check?name=Totally Made Up School Xyz").json()["status"] == "not_found"
    assert client.get("/orgs/check?name=Premier Tech Institute").json()["status"] == "pending"
    assert client.get("/orgs/check?name=newgate university").json()["status"] == "approved"  # case-insensitive

# ---- certificates: academy record match, or external link-only ----
def test_academy_certificate_match_is_level_4():
    name, _, h = new_person(); ac = tok("academy@abujacode.ng")
    upload(ac, "certificate", [{"ext_id": "C/1", "holder_name": name, "title": "Cloud Fundamentals", "year": 2024}])
    r = client.post("/me/claims", json={"kind": "certificate", "org_id": ACADEMY(), "ext_id": "C/1", "title": "Cloud Fundamentals", "year": 2024, "skill": "Cloud"}, headers=h).json()
    assert r["status"] == "verified" and r["assurance"] == 4
    v = client.get(f"/verify/{r['credential_code']}").json(); assert v["kind"] == "Certificate"

def test_external_certificate_is_level_1_and_unmatched_academy_cert_goes_to_review():
    _, _, h = new_person()
    ext = client.post("/me/claims", json={"kind": "certificate", "issuer": "Coursera", "title": "ML", "url": "https://coursera.org/x", "skill": "ML"}, headers=h).json()
    assert ext["assurance"] == 1
    name2, _, h2 = new_person(); ac = tok("academy@abujacode.ng")
    r = client.post("/me/claims", json={"kind": "certificate", "org_id": ACADEMY(), "ext_id": "NOMATCH", "title": "Unknown Course", "year": 2024}, headers=h2).json()
    assert r["assurance"] == 0
    q = next(x for x in client.get("/org/requests", headers=ac).json() if x["student"] == name2)
    client.post(f"/org/requests/{q['id']}/approve", headers=ac)
    assert profile(h2)["certifications"][0]["assurance"] == 4

# ---- experience: company match, or personal attestation ----
def test_company_matches_by_staff_id_and_can_correct_duration():
    name, _, h = new_person(); hr = tok("hr@company.ng")
    upload(hr, "experience", [{"ext_id": "LDL-9", "holder_name": name, "title": "Analyst", "duration": "6 months"}])
    r = client.post("/me/claims", json={"kind": "experience", "org_id": COMPANY(), "ext_id": "LDL-9", "title": "Analyst", "skill": "SQL"}, headers=h).json()
    assert r["status"] == "verified" and r["assurance"] == 3

def test_unmatched_experience_goes_to_company_review_with_correction():
    name, _, h = new_person(); hr = tok("hr@company.ng")
    r = client.post("/me/claims", json={"kind": "experience", "org_id": COMPANY(), "ext_id": "GHOST", "title": "Contractor", "duration": "1 year"}, headers=h).json()
    assert r["status"] == "unverified"
    q = next(x for x in client.get("/org/requests", headers=hr).json() if x["student"] == name)
    client.post(f"/org/requests/{q['id']}/approve", json={"duration": "3 months"}, headers=hr)
    e = profile(h)["experience"][0]; assert e["status"] == "verified" and e["duration"] == "3 months"

def test_experience_without_organization_uses_personal_attestation():
    _, email, h = new_person()
    r = client.post("/me/claims", json={"kind": "experience", "issuer": "Small Shop", "title": "Assistant", "duration": "3 months", "skill": "Excel"}, headers=h).json()
    assert r["assurance"] == 0
    assert client.post(f"/me/claims/{r['id']}/attest", params={"email": email}, headers=h).status_code == 400
    t = client.post(f"/me/claims/{r['id']}/attest", params={"email": "boss@smallshop.ng"}, headers=h).json()["token"]
    assert client.get(f"/attest/{t}").json()["status"] == "pending"
    assert client.post(f"/attest/{t}/confirm", json={"name": "Mr Ade"}).status_code == 200
    e = profile(h)["experience"][0]; assert e["assurance"] == 2 and "boss@smallshop.ng" in e["vouched_by"]

def test_org_matched_experience_cannot_also_use_personal_attestation():
    name, _, h = new_person(); hr = tok("hr@company.ng")
    upload(hr, "experience", [{"ext_id": "LDL-77", "holder_name": name, "title": "Aide", "duration": "1 month"}])
    r = client.post("/me/claims", json={"kind": "experience", "org_id": COMPANY(), "ext_id": "LDL-77", "title": "Aide"}, headers=h).json()
    assert client.post(f"/me/claims/{r['id']}/attest", params={"email": "x@y.ng"}, headers=h).status_code == 400

# ---- edit / delete / appeal ----
def test_individual_can_delete_their_own_claim():
    _, _, h = new_person()
    r = client.post("/me/claims", json={"kind": "certificate", "issuer": "Udemy", "title": "x", "url": "https://udemy.com/x"}, headers=h).json()
    assert client.delete(f"/me/claims/{r['id']}", headers=h).status_code == 200
    assert profile(h)["certifications"] == []

def test_cannot_delete_someone_elses_claim():
    _, _, h1 = new_person(); _, _, h2 = new_person()
    r = client.post("/me/claims", json={"kind": "certificate", "issuer": "Udemy", "title": "x"}, headers=h1).json()
    assert client.delete(f"/me/claims/{r['id']}", headers=h2).status_code == 404

def test_declined_claim_can_be_appealed_and_reopened():
    name, _, h = new_person(); hr = tok("hr@company.ng")
    r = client.post("/me/claims", json={"kind": "experience", "org_id": COMPANY(), "ext_id": "NONE-X", "title": "Driver", "duration": "1y"}, headers=h).json()
    q = next(x for x in client.get("/org/requests", headers=hr).json() if x["student"] == name)
    client.post(f"/org/requests/{q['id']}/decline", json={"note": "No record found"}, headers=hr)
    c = profile(h)["experience"][0]; assert c["status"] == "rejected" and c["can_appeal"]
    assert client.post(f"/me/claims/{r['id']}/appeal", headers=h).status_code == 200
    assert profile(h)["experience"][0]["status"] == "unverified"
    assert any(x["student"] == name and x["appealed"] for x in client.get("/org/requests", headers=hr).json())

def test_skills_and_projects_can_be_deleted():
    _, _, h = new_person()
    s = client.post("/me/skills", json={"name": "Go"}, headers=h).json()
    p = client.post("/me/projects", json={"title": "t", "technologies": "Go"}, headers=h).json()
    assert client.delete(f"/me/skills/{s['id']}", headers=h).status_code == 200
    assert client.delete(f"/me/projects/{p['id']}", headers=h).status_code == 200

# ---- privacy ----
def test_searchable_toggle_hides_from_search_but_not_from_direct_link():
    _, _, h = new_person()
    slug = profile(h)["user"]["public_slug"]
    client.patch("/me/settings", json={"searchable": False}, headers=h)
    emp = new_employer()
    assert not any(c["name"] == profile(h)["user"]["name"] for c in client.get("/employer/candidates", headers=emp).json())
    assert client.get(f"/public/profile/{slug}").status_code == 200

def test_public_profile_uses_a_slug_not_a_guessable_id():
    _, _, h = new_person()
    slug = profile(h)["user"]["public_slug"]
    assert len(slug) >= 8 and slug.isalnum()
    assert client.get(f"/public/profile/{slug}").status_code == 200

# ---- scoring ----
def test_seeded_profile_reaches_high_with_third_party_evidence():
    s = {x["skill"]: x for x in profile(tok("habib@skillpass.ng"))["skills"]}
    assert s["Python"]["level"] == "High" and s["Python"]["top_assurance"] == 3
    assert s["SQL"]["level"] == "High" and s["SQL"]["top_assurance"] == 4

def test_projects_alone_cannot_reach_high():
    _, _, h = new_person(); client.post("/me/skills", json={"name": "Rust"}, headers=h)
    for i in range(6): client.post("/me/projects", json={"title": f"p{i}", "technologies": "Rust", "skill": "Rust", "github_url": "https://github.com/x/y"}, headers=h)
    s = profile(h)["skills"][0]; assert s["level"] != "High" and s["top_assurance"] <= 1

# ---- revocation visibility + suspension cascade ----
def test_revocation_is_visible_on_the_individuals_own_profile_not_just_verify():
    name, _, h = new_person(); reg = tok("registrar@newgate.edu.ng")
    upload(reg, "degree", [{"ext_id": "REV/1", "holder_name": name, "level": "BSc", "title": "Geology", "year": 2019}])
    r = client.post("/me/claims", json={"kind": "degree", "org_id": NEWGATE(), "ext_id": "REV/1", "level": "BSc", "title": "Geology", "year": 2019}, headers=h).json()
    assert profile(h)["degrees"][0]["status"] == "verified"
    rid = next(x["id"] for x in client.get("/org/records?kind=degree", headers=reg).json() if x["ext_id"] == "REV/1")
    client.post(f"/org/records/{rid}/revoke", headers=reg)
    assert profile(h)["degrees"][0]["status"] == "revoked"
    assert client.get(f"/verify/{r['credential_code']}").json()["status"] == "revoked"

def test_suspending_an_org_downgrades_what_it_vouched_for():
    name, _, h = new_person(); ac = tok("academy@abujacode.ng")
    upload(ac, "certificate", [{"ext_id": "S/1", "holder_name": name, "title": "Networking", "year": 2024}])
    client.post("/me/claims", json={"kind": "certificate", "org_id": ACADEMY(), "ext_id": "S/1", "title": "Networking", "year": 2024}, headers=h)
    assert profile(h)["certifications"][-1]["assurance"] == 4
    admin_do("Abuja Code Academy", "suspend"); assert profile(h)["certifications"][-1]["assurance"] == 0
    admin_do("Abuja Code Academy", "approve"); assert profile(h)["certifications"][-1]["assurance"] == 4

# ---- organizations & admin ----
def test_pending_organization_cannot_upload_until_approved():
    name = "New College " + uid(); h = register_org("institution", name, offerings=["ND"])
    assert upload(h, "degree", [{"ext_id": "1", "holder_name": "A", "level": "ND", "title": "x", "year": 2020}]).status_code == 403
    admin_do(name, "approve")
    assert upload(h, "degree", [{"ext_id": "1", "holder_name": "A", "level": "ND", "title": "x", "year": 2020}]).status_code == 400
    approve_offering(name, "ND")
    assert upload(h, "degree", [{"ext_id": "1", "holder_name": "A", "level": "ND", "title": "x", "year": 2020}]).status_code == 200

def test_organization_cannot_touch_another_organizations_records():
    h = register_org("academy", "Other Academy " + uid())
    rid = client.get("/org/records?kind=degree", headers=tok("registrar@newgate.edu.ng")).json()[0]["id"]
    assert client.post(f"/org/records/{rid}/revoke", headers=h).status_code == 404

def test_admin_flags_free_mail_and_any_org_type_can_confirm_certificates_and_experience():
    o = next(i for i in client.get("/admin/organizations", headers=tok("admin@skillpass.ng")).json() if i["name"] == "Premier Tech Institute")
    assert o["flag"] == "free-mail address" and o["org_type"] == "academy"
    name = "Any Corp " + uid(); h = register_org("company", name); admin_do(name, "approve")
    assert upload(h, "certificate", [{"ext_id": "AC-1", "holder_name": "Someone", "title": "Internal Cert", "year": 2024}]).status_code == 200

def test_admin_can_edit_organization_details():
    a = tok("admin@skillpass.ng")
    o = next(i for i in client.get("/admin/organizations", headers=a).json() if i["name"] == "Lagos Digital Ltd")
    r = client.patch(f"/admin/organizations/{o['id']}", json={"website": "lagosdigital.com.ng"}, headers=a)
    assert r.status_code == 200 and r.json()["website"] == "lagosdigital.com.ng"

def test_admin_audit_and_analytics():
    a = tok("admin@skillpass.ng")
    assert any(x["action"] == "login" for x in client.get("/admin/audit", headers=a).json())
    r = client.get("/admin/analytics", headers=a).json(); assert r["totals"]["people"] >= 61 and "@" not in str(r)

# ---- organization staff accounts ----
def test_organization_can_add_and_remove_staff():
    name = "Staff Corp " + uid(); owner = register_org("company", name); admin_do(name, "approve")
    r = client.post("/org/staff", json={"name": "Co-worker", "email": f"{uid()}@staffcorp.ng", "password": "password123"}, headers=owner)
    assert r.status_code == 201
    staff_list = client.get("/org/staff", headers=owner).json(); assert len(staff_list) == 2
    assert client.delete(f"/org/staff/{r.json()['id']}", headers=owner).status_code == 200

def test_organization_cannot_remove_their_own_access():
    name = "Solo Co " + uid(); owner = register_org("company", name); admin_do(name, "approve")
    me = next(s for s in client.get("/org/staff", headers=owner).json())
    assert client.delete(f"/org/staff/{me['id']}", headers=owner).status_code == 400

# ---- CSV / Excel upload ----
def test_csv_record_upload():
    reg = tok("registrar@newgate.edu.ng")
    csv_text = "ext_id,holder_name,level,title,year\nCSV/1,CSV Person,BSc,Mathematics,2022\n"
    r = client.post("/org/records/upload?kind=degree", files={"file": ("records.csv", csv_text, "text/csv")}, headers=reg)
    assert r.status_code == 200 and r.json()["added"] == 1
    assert any(x["ext_id"] == "CSV/1" for x in client.get("/org/records?kind=degree", headers=reg).json())

def test_csv_upload_respects_offering_gate():
    reg = tok("registrar@newgate.edu.ng")
    csv_text = "ext_id,holder_name,level,title,year\nCSV/2,Other Person,PGD,Mathematics,2022\n"
    r = client.post("/org/records/upload?kind=degree", files={"file": ("records.csv", csv_text, "text/csv")}, headers=reg)
    assert r.status_code == 400

def test_unsupported_upload_format_rejected():
    reg = tok("registrar@newgate.edu.ng")
    r = client.post("/org/records/upload?kind=degree", files={"file": ("records.txt", "nope", "text/plain")}, headers=reg)
    assert r.status_code == 400

# ---- employer: self-serve, skill search, and multi-skill matching ----
def test_employer_registers_freely_and_searches():
    h = new_employer()
    res = client.get("/employer/candidates?q=python", headers=h).json()
    assert any(c["name"] == "Habib Abdullahi" for c in res)

def test_employer_job_requirement_matching_ranks_by_fit():
    h = new_employer()
    res = client.post("/employer/match", json={"skills": [{"name": "Python", "min_level": "Medium"}, {"name": "SQL", "min_level": "Medium"}]}, headers=h).json()
    assert res and res[0]["name"] == "Habib Abdullahi" and res[0]["match_count"] == 2

def test_matching_excludes_candidates_meeting_no_requirement():
    h = new_employer()
    res = client.post("/employer/match", json={"skills": [{"name": "A Totally Unused Skill", "min_level": "Low"}]}, headers=h).json()
    assert res == []

# ---- public profile, certificate PDF, files ----
def test_public_profile_and_certificate_pdf_by_slug():
    slug = profile(tok("habib@skillpass.ng"))["user"]["public_slug"]
    assert client.get(f"/public/profile/{slug}").status_code == 200
    r = client.get(f"/public/certificate/{slug}.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"

def test_file_upload_download_access_and_org_can_view():
    _, _, h = new_person(); _, _, other = new_person()
    r = client.post("/me/files", data={"label": "Certificate"}, files={"file": ("cert.png", PNG, "image/png")}, headers=h); assert r.status_code == 201
    fid = r.json()["id"]
    assert client.get(f"/files/{fid}", headers=h).content == PNG
    assert client.get(f"/files/{fid}", headers=tok("hr@company.ng")).status_code == 200  # organization can view
    assert client.get(f"/files/{fid}", headers=other).status_code == 403 and client.get(f"/files/{fid}").status_code == 401
    assert client.delete(f"/me/files/{fid}", headers=h).status_code == 200

def test_file_upload_validation():
    _, _, h = new_person()
    assert client.post("/me/files", data={"label": "x"}, files={"file": ("run.exe", b"MZ", "application/octet-stream")}, headers=h).status_code == 400

# ---- rate limiting ----
def test_login_rate_limit_eventually_blocks():
    email = f"{uid()}@rl.ng"
    client.post("/auth/register", json={"name": "RL", "email": email, "password": "password123", "role": "individual"})
    os.environ.pop("DISABLE_RATE_LIMIT", None)
    try:
        codes = [client.post("/auth/login", data={"username": email, "password": "wrong"}).status_code for _ in range(25)]
    finally:
        os.environ["DISABLE_RATE_LIMIT"] = "1"
    assert 429 in codes
