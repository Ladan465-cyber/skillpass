"""python -m app.seed  (demo password for all accounts: Skillpass@2026)"""
import random, secrets
from .core import Base, engine, SessionLocal, hash_pw, new_slug
from .models import *

PW = "Skillpass@2026"
SK = ["Python", "SQL", "JavaScript", "Data Analysis", "Cybersecurity", "Cloud", "UI Design", "Project Management"]
ST = ["Lagos", "Lagos", "Lagos", "FCT", "Kano", "Enugu", "Rivers", "Oyo", "Kaduna", "Anambra"]
FN = ["Chinedu", "Aisha", "Tunde", "Ngozi", "Ibrahim", "Funke", "Emeka", "Zainab", "Segun", "Amara"]
LN = ["Okafor", "Bello", "Adeyemi", "Eze", "Musa", "Balogun", "Nwosu", "Sani", "Ogunleye", "Obi"]
PROG = ["Computer Science", "Information Technology", "Electrical Engineering", "Statistics", "Business Administration"]

def run():
    Base.metadata.create_all(engine); db = SessionLocal()
    if db.query(User).first(): return print("Already seeded")
    H = hash_pw(PW)
    mkorg = lambda n, t, web, em, acc, st="approved": Organization(name=n, org_type=t, website=web, official_email=em, accreditation=acc, status=st)
    ng = mkorg("Newgate University", "institution", "newgate.edu.ng", "registrar@newgate.edu.ng", "NUC accredited (demo record)")
    ac = mkorg("Abuja Code Academy", "academy", "abujacode.ng", "academy@abujacode.ng", "CAC registered (demo record)")
    co = mkorg("Lagos Digital Ltd", "company", "company.ng", "hr@company.ng", "CAC registered (demo record)")
    p1 = mkorg("Premier Tech Institute", "academy", "premiertech.ng", "premiertech.training@gmail.com", "None provided", "pending")
    p2 = mkorg("Kano AgriData Ltd", "company", "kanoagridata.ng", "hr@kanoagridata.ng", "CAC registered (demo record)", "pending")
    db.add_all([ng, ac, co, p1, p2]); db.flush()
    # Newgate offers a wide range of degrees, but is only APPROVED for undergraduate + a couple of postgraduate levels,
    # to show that admin approval is per qualification level, not all-or-nothing.
    ng_offer = {"ND": False, "HND": False, "BSc": True, "BEng": True, "MSc": True, "PhD": False}
    db.add_all([Offering(org_id=ng.id, label=l, approved=a) for l, a in ng_offer.items()])
    db.add_all([Offering(org_id=ac.id, label=l, approved=True) for l in ["Python for Data Science", "SQL for Data Analysis", "Cloud Fundamentals"]])
    db.add_all([Offering(org_id=ac.id, label="UI/UX Design", approved=False)])  # requested, awaiting admin approval
    db.flush()
    mk = lambda n, e, r, **k: User(name=n, email=e, password_hash=H, role=r, public_slug=new_slug(), **k)
    db.add_all([mk("Platform Admin", "admin@skillpass.ng", "admin"), mk("Newgate Registrar", "registrar@newgate.edu.ng", "organization", org_id=ng.id),
                mk("Abuja Code Academy Admin", "academy@abujacode.ng", "organization", org_id=ac.id), mk("Lagos Digital HR", "hr@company.ng", "organization", org_id=co.id),
                mk("Lagos Digital Recruiter", "recruit@company.ng", "employer", company="Lagos Digital Ltd", state="Lagos")])
    h = mk("Habib Abdullahi", "habib@skillpass.ng", "individual", state="Kano"); db.add(h); db.flush()

    rec = lambda o, k, m, t, y, lv="", du="": OrgRecord(org_id=o.id, kind=k, ext_id=m, holder_name=h.name, level=lv, title=t, year=y, duration=du)
    r1 = rec(ng, "degree", "NGU/17/0421", "Computer Science", 2021, "BSc")
    r2 = rec(ng, "degree", "NGU/22/0088", "Data Science", 2024, "MSc")            # left unclaimed for the live demo
    c1 = rec(ac, "certificate", "ACA/2022/0117", "SQL for Data Analysis", 2022)
    c2 = rec(ac, "certificate", "ACA/2023/0342", "Python for Data Science", 2023)  # left unclaimed
    x1 = rec(co, "experience", "LDL-0042", "Data Intern", 2023, du="6 months")
    db.add_all([r1, r2, c1, c2, x1]); db.flush()

    def cl(kind, **k): return Claim(user_id=h.id, kind=kind, status="verified", **k)
    db.add_all([cl("degree", org_id=ng.id, level="BSc", title="Computer Science", year=2021, ext_id="NGU/17/0421", record_id=r1.id, credential_code="NGU7K2M9QA"),
                cl("certificate", org_id=ac.id, issuer=ac.name, title="SQL for Data Analysis", year=2022, ext_id="ACA/2022/0117", skill="SQL", record_id=c1.id, credential_code="ACA5T9X2LK"),
                cl("experience", org_id=co.id, issuer=co.name, title="Data Intern", duration="6 months", ext_id="LDL-0042", skill="Python", record_id=x1.id),
                Skill(user_id=h.id, name="Python"), Skill(user_id=h.id, name="SQL"),
                Project(user_id=h.id, title="Naira exchange-rate tracker", description="Scrapes and charts daily rates", technologies="Python, SQL", skill="Python", github_url="https://github.com/example/rates"),
                Project(user_id=h.id, title="Clinic appointment API", description="REST API for a Kano clinic", technologies="Python", skill="Python", github_url="https://github.com/example/clinic"),
                Project(user_id=h.id, title="Sales dashboard", description="Retail analytics", technologies="SQL, Data Analysis", skill="SQL", github_url="https://github.com/example/sales-dashboard"),
                Project(user_id=h.id, title="Inventory reconciler", description="Matches warehouse counts to invoices", technologies="SQL", skill="SQL")])

    for i in range(60):
        n = f"{random.choice(FN)} {random.choice(LN)}"; y = random.randint(2018, 2025); pg = random.choice(PROG); lv = random.choice(["BSc", "BEng", "MSc"])
        u = User(name=n, email=f"user{i}@demo.ng", password_hash=H, role="individual", state=random.choice(ST), public_slug=new_slug()); db.add(u); db.flush()
        m = f"NGU/{y % 100}/{1000 + i}"
        r = OrgRecord(org_id=ng.id, kind="degree", ext_id=m, holder_name=n, level=lv, title=pg, year=y); db.add(r); db.flush()
        db.add(Claim(user_id=u.id, kind="degree", org_id=ng.id, level=lv, title=pg, year=y, ext_id=m, status="verified", record_id=r.id, credential_code=secrets.token_hex(5).upper()))
        for s in random.sample(SK, random.randint(1, 3)):
            db.add(Skill(user_id=u.id, name=s))
            if random.random() < .6: db.add(Project(user_id=u.id, title=f"{s} project", technologies=s, skill=s, github_url="https://github.com/example/demo"))
            if random.random() < .4: db.add(Claim(user_id=u.id, kind="certificate", org_id=ac.id, issuer=ac.name, title=f"{s} essentials", skill=s, status="verified", record_id=None, credential_code=secrets.token_hex(5).upper()))
    db.commit(); print("Seeded. Demo password:", PW)

if __name__ == "__main__": run()
