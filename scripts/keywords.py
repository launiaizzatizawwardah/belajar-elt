"""
Daftar kata kunci IT dan aturan filter lowongan IT yang dipakai bersama
oleh tahap extract (pencarian) dan transform (filter data lowongan).
"""
import re

# Kata kunci pencarian lowongan IT (role/teknologi).
IT_KEYWORDS = [
    "IT",
    "Information Technology",
    "Software",
    "Programmer",
    "Developer",
    "Web Developer",
    "Data Analyst",
    "Data Engineer",
    "Data Scientist",
    "Network",
    "System Analyst",
    "Cyber Security",
    "Cybersecurity",
    "QA Engineer",
    "Quality Assurance",
    "UI UX",
    "UI/UX",
    "DevOps",
    "Database",
    "Cloud Engineer",
    "Mobile Developer",
    # Tambahan peran/istilah IT yang umum.
    "Software Engineer",
    "Backend Developer",
    "Frontend Developer",
    "Full Stack Developer",
    "Android Developer",
    "iOS Developer",
    "Flutter Developer",
    "Machine Learning Engineer",
    "AI Engineer",
    "Business Intelligence",
    "Database Administrator",
    "System Administrator",
    "Network Engineer",
    "Security Engineer",
    "IT Support",
    "Technical Support",
    "Site Reliability Engineer",
    "Game Developer",
    "Computer Science",
    "Teknologi Informasi",
    "Teknik Informatika",
    "Sistem Informasi",
    "Ilmu Komputer",
    "Analis Data",
    "Pengembang Perangkat Lunak",
    "Keamanan Siber",
    "Jaringan Komputer",
    "Basis Data",
]

# Query pencarian: tambahkan konteks Indonesia agar hasil tetap lokal.
SEARCH_KEYWORDS = [f"{kw} Indonesia" for kw in IT_KEYWORDS]

# Istilah IT untuk skoring relevansi Zenodo (pencocokan substring pada teks
# yang sudah di-lowercase; hindari istilah terlalu pendek seperti "it").
ZENODO_IT_TERMS = sorted({
    kw.lower()
    for kw in IT_KEYWORDS
    if len(kw) >= 4 and kw.lower() != "it"
} | {
    "information technology", "teknologi informasi", "computer science",
    "ilmu komputer", "informatika", "software", "perangkat lunak",
    "programmer", "pemrogram", "developer", "pengembang",
    "data analyst", "analis data", "data engineer", "data scientist",
    "data science", "network", "jaringan", "system analyst",
    "cyber security", "cybersecurity", "keamanan siber",
    "quality assurance", "qa engineer", "ui ux", "ui/ux", "devops",
    "database", "basis data", "cloud", "mobile developer",
    "web developer", "backend", "frontend", "full stack", "android",
    "ios", "flutter", "machine learning", "artificial intelligence",
    "ai engineer", "business intelligence", "it support",
    "technical support", "site reliability", "game developer",
})

# ---------------------------------------------------------------------------
# Filter lowongan IT untuk tahap transform
# ---------------------------------------------------------------------------

# Kategori pekerjaan (job_function/job_role/category) yang menandakan IT.
IT_CATEGORY_PATTERN = re.compile(
    r"(?i)("
    r"komputer|teknologi\s+informasi|informatika|"
    r"computer\s+science|information\s+technology|"
    r"\bsoftware\b|perangkat\s+lunak|"
    r"sistem\s+informasi|information\s+system"
    r")"
)

# Pola judul lowongan IT.
IT_TITLE_PATTERN = re.compile(
    r"(?i)("
    r"\bit\b|information\s+technology|teknologi\s+informasi|informatika|"
    r"ilmu\s+komputer|computer\s+science|computer|komputer|"
    r"sistem\s+informasi|information\s+system|"
    r"software|perangkat\s+lunak|programmer|pemrogram|developer|"
    r"pengembang\s+(perangkat\s+lunak|web|aplikasi|software|mobile|sistem)|"
    r"web\s*(developer|programmer)|frontend|front[\s-]*end|"
    r"backend|back[\s-]*end|full[\s-]*stack|"
    r"mobile\s+(developer|engineer|app)|\bandroid\b|\bios\b|flutter|"
    r"react\s+native|wordpress|laravel|"
    r"data\s*(analyst|analis|analys\w*|engineer|scientist|science|"
    r"analytics|analytic|architect|architecture|specialist|lead|head|"
    r"warehouse|mining|ops|operations|center|platform|governance|"
    r"manager|management|insight|product|migration|visuali[sz]\w*)|"
    r"analis\s+data|analisis\s+data|analitik\s+data|"
    r"machine\s+learning|\bml\b|\bai\b|artificial\s+intelligence|"
    r"kecerdasan\s+buatan|deep\s+learning|computer\s+vision|\bnlp\b|"
    r"\bllm\b|generative\s+ai|"
    r"business\s+intelligence|\betl\b|big\s+data|analytics\s+engineer|"
    r"network|jaringan|sysadmin|system\s+admin|system\s+analyst|"
    r"systems?\s+analyst|system\s+administrator|system\s+engineer|"
    r"system[s]?\b.*\banalyst\b|analis\s+sistem|"
    r"cyber[\s-]*security|keamanan\s+(siber|informasi)|"
    r"security\s+(engineer|analyst|administrator|specialist)|"
    r"penetration\s+tester|pentest|soc\s+analyst|information\s+security|"
    r"qa\s+(engineer|analyst|tester|lead|specialist)|"
    r"quality\s+assurance\s+(engineer|analyst|tester)|"
    r"software\s+tester|automation\s+tester|test\s+automation|\bsdet\b|"
    r"ui[\s/-]*ux|ux[\s/-]*ui|\bui\s+(designer|engineer|developer)|"
    r"\bux\s+(designer|engineer|researcher)|"
    r"user\s+experience|user\s+interface|interaction\s+designer|"
    r"devops|devsecops|site\s+reliability|\bsre\b|platform\s+engineer|"
    r"infrastructure\s+engineer|"
    r"cloud\s+(engineer|architect|infrastructure|administrator)|"
    r"\baws\b|\bazure\b|\bgcp\b|kubernetes|"
    r"database|basis\s+data|\bdba\b|sql\s+developer|oracle\s+developer|"
    r"embedded|firmware|\biot\b|game\s+developer|webmaster|"
    r"helpdesk|help\s+desk|service\s+desk|technical\s+support|"
    r"\bit\s+(support|staff|officer|manager|supervisor|helpdesk|"
    r"technician|engineer|administrator|audit|specialist|developer|"
    r"programmer|project)|"
    r"teknisi\s+komputer|operator\s+komputer|computer\s+operator|"
    r"solutions?\s+architect|application\s+(development|developer|engineer|"
    r"support|operations?|analyst|programmer|administrator|architect)|"
    r"\bmis\b"
    r")"
)

# Frasa data yang biasanya administrasi/entry (bukan pekerjaan IT).
NON_IT_DATA_PATTERN = re.compile(
    r"(?i)("
    r"\bdata\s+(entry|input|entri|admin|inventory|inventaris|collection|"
    r"collector|processing|pemrosesan|compliance|protection|research|"
    r"riset|preparation|verification|verifikasi|warehouse|gudang|drafter|"
    r"lab|laboratory|monitoring|control|media|treasury|exchange)\b|"
    r"\b(entry|input|entri)\s+data\b|"
    r"\b(admin|staff|staf|operator)\s+data\b|"
    r"\bmaster\s+data\b|"
    r"\bdata\s+(admin|staff|staf|clerk)\b"
    r")"
)

# Judul programmer yang sebenarnya pekerjaan mesin/industri, bukan IT.
NON_IT_MACHINE_PATTERN = re.compile(
    r"(?i)\b(cnc|plc|mesin)\b"
)

# Judul sales/marketing murni (bukan posisi teknis IT).
SALES_MARKETING_PATTERN = re.compile(
    r"(?i)\b(sales|marketing|account\s+manager|business\s+development)\b"
)
TECHNICAL_ROLE_PATTERN = re.compile(
    r"(?i)(developer|programmer|engineer|analyst|analis|support|admin|"
    r"administrator|specialist|consultant|architect|designer|tester|"
    r"technician|teknisi|operator|scientist)"
)


def is_it_job(title, category) -> bool:
    """Menentukan apakah sebuah lowongan termasuk lowongan IT."""
    title_text = "" if title is None else str(title)
    category_text = "" if category is None else str(category)

    if IT_CATEGORY_PATTERN.search(category_text):
        return True

    # Lowongan sales/marketing murni (mis. "IT Sales", "Account Manager IT")
    # tidak dihitung sebagai lowongan teknis IT.
    if SALES_MARKETING_PATTERN.search(title_text) and not TECHNICAL_ROLE_PATTERN.search(title_text):
        return False

    if NON_IT_MACHINE_PATTERN.search(title_text) and not re.search(
        r"(?i)(software|developer|data|network|system|web|mobile|cloud|"
        r"devops|database|qa\b|ui[\s/-]*ux)",
        title_text,
    ):
        return False

    # Peran IT yang spesifik dicek lebih dulu (mis. "Staff Data Analyst"
    # tetap dianggap IT meskipun ada kata "staff data").
    if IT_TITLE_PATTERN.search(title_text):
        return True

    if NON_IT_DATA_PATTERN.search(title_text):
        return False

    # Peran data lain (mis. "Head of Data", "Data Manager") yang bukan
    # aktivitas entry/admin.
    if re.search(r"(?i)\bdata\b", title_text):
        return True

    return False
