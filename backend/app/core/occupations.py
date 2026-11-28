"""Deterministic Swedish JobTech occupation_label -> English role-area translator ($0 LLM cost)."""

from __future__ import annotations

import re

_EXACT_OCCUPATION_EN: dict[str, str] = {
    "Mjukvaruutvecklare": "Software Developer",
    "Lagerarbetare": "Warehouse Associate",
    "Systemutvecklare/Programmerare": "Systems Developer / Programmer",
    "Kundtjänstmedarbetare": "Customer Support",
    "Fordonstekniker/Bilmekaniker/Personbilsmekaniker": "Automotive Technician",
    "Truckförare": "Forklift Operator",
    "Account manager/AM": "Account Manager",
    "Inköpare": "Buyer / Procurement",
    "Devops utvecklare": "DevOps Engineer",
    "Däckmontör/Däck- och hjulmekaniker": "Tire Technician",
    "Projektledare, IT": "IT Project Manager",
    "Elektronikmontör": "Electronics Assembler",
    "Innesäljare": "Inside Sales",
    "Redovisningsekonom": "Accountant",
    "Fordonsingenjör": "Automotive Engineer",
    "Montör metallprodukter": "Metal Products Assembler",
    "Ekonomiassistent": "Finance Assistant",
    "Fullstack-utvecklare": "Fullstack Developer",
    "Terminalarbetare": "Terminal / Logistics Worker",
    "Civilingenjör, systemutveckling": "M.Sc. Systems Engineering",
    "Administrativ assistent": "Administrative Assistant",
    "Helpdesktekniker/Supporttekniker": "IT Support / Helpdesk",
    "Projektledare, industri": "Industrial Project Manager",
    "IT-arkitekt/Lösningsarkitekt": "IT / Solutions Architect",
    "Budbilsförare": "Delivery Driver",
    "Dataingenjör": "Data / Computer Engineer",
    "CNC-operatör/FMS-operatör": "CNC / FMS Operator",
    "Projekteringsingenjör, bygg och anläggning": "Civil / Structural Design Engineer",
    "Fordonsmontör": "Automotive Assembler",
    "Rekryterare/Rekryteringskonsult": "Recruiter / Recruitment Consultant",
    "Backend-utvecklare": "Backend Developer",
    "Lastbilsmekaniker": "Truck Mechanic",
    "Mjukvarutestare": "Software Tester / QA",
    "Controller": "Financial Controller",
    "Svetsare, manuell": "Welder",
    "Elektronikkonstruktör": "Electronics Design Engineer",
    "Testutvecklare": "Test Automation Engineer",
    "UX-designer": "UX Designer",
    "Business controller": "Business Controller",
    "Civilingenjör, konstruktion, elektronik": "M.Sc. Electronics Design Engineer",
    "Personalchef/HR-chef": "HR Manager",
    "Systemadministratör": "Systems Administrator",
    "Projektledare, bygg och anläggning": "Construction Project Manager",
    "Affärsjurist": "Corporate Counsel / Legal",
    "Civilingenjör, konstruktion, maskin": "M.Sc. Mechanical Design Engineer",
    "Distributionsförare": "Distribution Driver",
    "Kravanalytiker": "Requirements Analyst",
    "Systemtestare": "System Tester",
    "Hårdvarukonstruktör": "Hardware Design Engineer",
    "Logistiker": "Logistics Specialist",
    "Orderadministratör": "Order Administrator",
    "Produktionstekniker, maskin/Produktionstekniker, verkstad": "Production Engineer",
    "Verkstadsmekaniker/Verkstadstekniker": "Workshop Technician",
    "Civilingenjör, forskning och utveckling, kemi": "M.Sc. Chemical R&D Engineer",
    "IT-tekniker/Datatekniker": "IT Technician",
    "Key account manager/KAM": "Key Account Manager",
    "Molntekniker/Cloudutvecklare": "Cloud Engineer",
    "Designer": "Designer",
    "Ekonomichef": "Finance Manager / CFO",
    "Systemtestare/Funktionstestare": "System / Functional Tester",
    "Verksamhetsutvecklare": "Business / Operations Developer",
    "Bilplåtslagare/Bilskade- och karosserireparatör": "Auto Body Technician",
    "Frontend-utvecklare": "Frontend Developer",
    "Installationselektriker": "Installation Electrician",
    "Projektledare, offentlig verksamhet": "Public Sector Project Manager",
    "Redovisningskonsult": "Accounting Consultant",
    "Serviceelektriker, installation": "Service Electrician",
    "Telefonförsäljare": "Telesales Representative",
    "Testledare": "Test Manager / QA Lead",
    "Underhållsmekaniker": "Maintenance Technician",
    "Civilingenjör, kvalitet, elektronik": "M.Sc. Electronics Quality Engineer",
    "Civilingenjör, maskin": "M.Sc. Mechanical Engineer",
    "Företagssäljare": "B2B Sales",
    "Handläggare, offentlig förvaltning/Utredare, offentlig förvaltning": "Public Administration Officer",
    "IT-arkitekt": "IT Architect",
    "IT-säkerhetsanalytiker": "IT Security Analyst",
    "Konstruktör, tillverkningsindustri": "Manufacturing Design Engineer",
    "Kundmottagare/Arbetsledare bilverkstad": "Service Advisor / Workshop Supervisor",
    "Kvalitetsingenjör, maskin/Kvalitetstekniker, maskin": "Quality Engineer",
    "Logistikingenjör": "Logistics Engineer",
    "Manager/Agent inom kultur och underhållning": "Talent / Operations Manager",
    "Maskinkonstruktör": "Mechanical Design Engineer",
    "Nätverkstekniker": "Network Engineer",
    "Affärsanalytiker/Business analyst": "Business Analyst",
    "Automationsingenjör, maskin": "Automation Engineer",
    "Elmontör": "Electrical Assembler",
    "Fastighetsförvaltare": "Property Manager",
    "HR business partner/HR BP": "HR Business Partner",
    "Manager": "Manager",
    "Materialplanerare": "Material Planner",
    "Produktägare, IT": "IT Product Owner",
    "Servicetekniker, maskin": "Field Service Technician",
    "Arbetsmiljöingenjör": "HSE / Work Environment Engineer",
    "Arkivarie": "Archivist / Records Specialist",
    "Byggledare": "Construction Manager",
    "Byggnadskalkylator/Anbudsingenjör": "Cost Estimator / Bid Engineer",
    "Civilingenjör, produktion, maskin": "M.Sc. Production Engineer",
    "Elingenjör": "Electrical Engineer",
    "Enhetschef, offentlig förvaltning": "Public Sector Unit Manager",
    "Finansiell controller": "Financial Controller",
    "HR-specialist/HR-advisor": "HR Specialist / Advisor",
    "IT-säkerhetstekniker": "IT Security Technician",
    "Installationstekniker": "Installation Technician",
    "Kontorsreceptionist": "Office Receptionist",
    "Kvalitetskoordinator": "Quality Coordinator",
    "Maskinoperatör, mekanisk verkstad": "Machine Operator",
    "Projektledare logistik": "Logistics Project Manager",
    "Utesäljare": "Field Sales",
    "Avsynare, elteknik": "Electrical Quality Inspector",
    "Civilingenjör, anläggning": "M.Sc. Civil Engineer",
    "Datasäkerhetsansvarig": "Information Security Manager",
    "Entreprenadingenjör": "Contracting Engineer",
    "Kvalitetssamordnare": "Quality Coordinator",
    "Maskinoperatör, ytbehandling": "Surface Treatment Operator",
    "Onlinemarknadsförare": "Digital Marketer",
    "Produktionsplanerare, tillverkningsindustri": "Production Planner",
    "Projektledare, el": "Electrical Project Manager",
    "Servicetekniker, tåg": "Rail Service Technician",
    "Systemarkitekt": "Systems Architect",
    "Säkerhetsadministratör, IT": "IT Security Administrator",
    "Teamledare": "Team Lead",
    "Applikationsutvecklare": "Application Developer",
    "Data scientist": "Data Scientist",
    "Elkonstruktör": "Electrical Design Engineer",
    "Fordonslackerare": "Automotive Painter",
    "Förskollärare": "Preschool Teacher",
    "Instrumentelektriker/Instrumenttekniker": "Instrumentation Technician",
    "Löneadministratör": "Payroll Specialist",
    "Miljöarbetare/Renhållningsarbetare": "Environmental / Sanitation Worker",
    "Produktionschef, tillverkning": "Production Manager",
    "Produktionsingenjör, maskin": "Production Engineer",
    "Projektledare, maskin": "Mechanical Project Manager",
    "Servicetekniker, elektronik": "Electronics Service Technician",
    "Civilingenjör, produktion, elektronik": "M.Sc. Electronics Production Engineer",
    "Dataanalytiker": "Data Analyst",
    "Databasadministratör": "Database Administrator",
    "Drifttekniker, data": "IT Operations Technician",
    "Fastighetstekniker/Drifttekniker, fastighet": "Building Operations Technician",
    "Finansekonom": "Finance Specialist",
    "Godsmottagare": "Goods Receiver",
    "IT-tekniker": "IT Technician",
    "Inköpschef": "Procurement Manager",
    "Platskoordinator": "Site Coordinator",
    "Produktionschef, anläggning": "Site Production Manager",
    "Supply chain manager/SCM manager": "Supply Chain Manager",
    "Systemansvarig": "Systems Manager",
    "Mobilutvecklare/Apputvecklare": "Mobile App Developer",
    "Configuration Manager/CM": "Configuration Manager",
    "IT-säkerhetschef": "CISO / IT Security Manager",
    "IT-jurist": "IT Legal Counsel",
    "IT-utredare": "IT Analyst",
    "Informationsarkitekt": "Information Architect",
    "Infrastrukturspecialist, It": "IT Infrastructure Specialist",
    "Processingenjör, kemiteknik": "Chemical Process Engineer",
    "Svetsingenjör": "Welding Engineer",
    "Besiktningsingenjör": "Inspection Engineer",
    "Brandingenjör": "Fire Protection Engineer",
    "Civilingenjör, elkraft": "M.Sc. Power Systems Engineer",
    "Civilingenjör, teknisk fysik": "M.Sc. Engineering Physics",
    "Projektledare, telekom": "Telecom Project Manager",
    "Provningsingenjör, el-tele": "Electrical / Telecom Test Engineer",
    "Underhållsingenjör elkraft": "Power Maintenance Engineer",
    "Kvalitetschef": "Quality Manager",
    "Marknadschef": "Marketing Manager",
    "Underhållschef": "Maintenance Manager",
    "Verkställande direktör/VD": "CEO / Managing Director",
    "UI-designer": "UI Designer",
    "Technical artist": "Technical Artist",
}

_DOMAIN_WORDS_EN: dict[str, str] = {
    "systemutveckling": "Systems Engineering",
    "elektronik": "Electronics",
    "maskin": "Mechanical",
    "elkraft": "Power Systems",
    "bygg": "Construction",
    "anläggning": "Civil Engineering",
    "kemi": "Chemical",
    "kemiteknik": "Chemical Engineering",
    "produktion": "Production",
    "kvalitet": "Quality",
    "telekom": "Telecom",
    "logistik": "Logistics",
    "industri": "Industrial",
    "data": "IT / Data",
    "it": "IT",
    "el": "Electrical",
    "fastighet": "Property",
    "miljö": "Environmental",
    "energi": "Energy",
}


def _translate_domain_suffix(suffix: str) -> str:
    parts = [p.strip().lower() for p in re.split(r"[,/]", suffix) if p.strip()]
    mapped = [_DOMAIN_WORDS_EN.get(p, p.capitalize()) for p in parts]
    return " / ".join(dict.fromkeys(mapped))


def translate_occupation_label(sv_label: str) -> str:
    """Deterministically translate a Swedish JobTech occupation_label into clean English."""
    clean = sv_label.strip()
    if not clean:
        return clean
    if clean in _EXACT_OCCUPATION_EN:
        return _EXACT_OCCUPATION_EN[clean]

    lower = clean.lower()
    if lower.startswith("civilingenjör,"):
        rest = _translate_domain_suffix(clean.split(",", 1)[1])
        return f"M.Sc. Engineer ({rest})" if rest else "M.Sc. Engineer"
    if lower.startswith("projektledare"):
        rest = _translate_domain_suffix(clean.split(",", 1)[1]) if "," in clean else ""
        return f"{rest} Project Manager" if rest else "Project Manager"
    if "kvalitetsingenjör" in lower or "kvalitetstekniker" in lower:
        return "Quality Engineer"
    if "servicetekniker" in lower:
        return "Service Technician"
    if "maskinoperatör" in lower:
        return "Machine Operator"
    if "utvecklingsingenjör" in lower:
        return "R&D / Development Engineer"
    if "drifttekniker" in lower:
        return "Operations Technician"
    if "underhållsingenjör" in lower:
        return "Maintenance Engineer"
    if "produktionsingenjör" in lower:
        return "Production Engineer"
    if "elkonstruktör" in lower:
        return "Electrical Design Engineer"
    if "maskinkonstruktör" in lower:
        return "Mechanical Design Engineer"
    if "säkerhet" in lower and "it" in lower:
        return "IT Security Specialist"
    if "konsult" in lower and "rekryter" in lower:
        return "Recruitment Consultant"

    return clean
