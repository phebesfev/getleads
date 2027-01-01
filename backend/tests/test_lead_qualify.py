from app.models.customer_profile import CustomerProfile
from app.services.lead_qualify import (
    accept_lead,
    extract_people_from_pages,
    is_school_profile,
    parse_linkedin_google_result,
)


def _profile() -> CustomerProfile:
    return CustomerProfile(
        user_id="user-1",
        company_name="Askuala Link",
        website_url="https://www.askualalink.com",
        product_description="School management software",
        location="Ethiopia",
        target_roles=["School Principal"],
    )


def test_parse_linkedin_google_title() -> None:
    parsed = parse_linkedin_google_result(
        {
            "title": "Kidist Eshetu - Instructor at Government Employees College | LinkedIn",
            "url": "https://et.linkedin.com/in/kidist-eshetu-b0aaa156",
            "description": "Instructor at Government Employees College",
        }
    )
    assert parsed is not None
    assert parsed["name"] == "Kidist Eshetu"
    assert parsed["company"] == "Government Employees College"


def test_school_software_stays_school_only_but_mixed_seller_does_not() -> None:
    school = _profile()
    mixed = CustomerProfile(
        user_id="user-1",
        company_name="Genshifter Technologies",
        website_url="https://www.genshifter.com",
        product_description="IT services, ERP systems, and school management systems",
        industry="IT services",
        location="Addis Ababa, Ethiopia",
        target_roles=["IT Manager", "School Principal", "Hospital Administrator"],
    )
    assert is_school_profile(school) is True
    assert is_school_profile(mixed) is False


def test_accept_lead_keeps_buyer_and_drops_vendor_page() -> None:
    profile = _profile()
    kept = accept_lead(
        {
            "name": "Hanna Bekele",
            "role": "School Principal",
            "company": "Blue Nile Academy",
            "url": "https://linkedin.com/in/hanna-bekele",
        },
        profile,
    )
    dropped = accept_lead(
        {
            "name": "SchoolDeck",
            "role": "Company page",
            "company": "SchoolDeck",
            "url": "https://tfa.schooldeck.app/school-management-software/ethiopia",
            "description": "School Management Software for Ethiopia",
        },
        profile,
    )
    assert kept is not None
    assert kept["company"] == "Blue Nile Academy"
    assert dropped is None
    tour_owner = accept_lead(
        {
            "name": "Mohammed Nasir",
            "role": "Owner",
            "company": "Aberus Ethiopia Tours",
            "url": "https://linkedin.com/in/mohammed-nasir",
        },
        profile,
    )
    assert tour_owner is None


def test_public_page_keeps_person_only_when_page_names_person_and_company(monkeypatch) -> None:
    profile = _profile()
    monkeypatch.setattr(
        "app.services.lead_qualify.call_deepseek_json",
        lambda _sys, _usr: {
            "leads": [
                {
                    "name": "Hanna Bekele",
                    "role": "School Principal",
                    "company": "Blue Nile Academy",
                    "url": "https://school.example/staff",
                },
                {
                    "name": "Invented Person",
                    "role": "School Principal",
                    "company": "Missing School",
                    "url": "https://school.example/staff",
                },
            ]
        },
    )
    kept = extract_people_from_pages(
        [
            {
                "title": "Staff",
                "url": "https://school.example/staff",
                "text": "Hanna Bekele is the School Principal at Blue Nile Academy in Addis Ababa.",
            }
        ],
        profile,
    )
    assert len(kept) == 1
    assert kept[0]["name"] == "Hanna Bekele"
    assert kept[0]["company"] == "Blue Nile Academy"
