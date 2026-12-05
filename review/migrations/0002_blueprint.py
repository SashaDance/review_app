from django.db import migrations

SOURCE_2025 = "https://prc.gov.ph/sites/default/files/2025-11%20published%20tos%20BOPT.pdf"
SOURCE_2022 = "https://prc.gov.ph/sites/default/files/2022%20-11%20Annex%20A%20PTeacher.pdf"

# Page numbers refer to the PDF viewer, including the resolution before Annex A.
CATALOG = [
    ("general-education", "General Education", None, "GE", [
        (4, "Purposive Communication in English"),
        (4, "Malayuning Komunikasyon sa Wikang Filipino"),
        (4, "Readings in Philippine History and Society"),
        (4, "The Life and Works of Rizal"),
        (4, "The Contemporary World"),
        (5, "Art Appreciation"),
        (5, "Science and Technology"),
        (5, "Mathematics"),
        (5, "Ethics"),
        (5, "Understanding the Self"),
    ]),
    ("professional-education", "Professional Education", None, "PE", [
        (9, "Foundations of the Teaching-Learning Process"),
        (9, "The Professional Teacher"),
        (10, "The Teacher and the School Curriculum"),
        (10, "Methods and Strategies of Teaching"),
        (10, "Educational Technology"),
        (11, "Headstart for Toddlers, Child and Adolescent"),
        (11, "Validating Theoretical Knowledge in the Actual Assessment of Learning"),
        (12, "Documentation of Experiential Learning"),
        (12, "Action Research"),
    ]),
    ("majoring", "Majoring", None, "", []),
    ("filipino", "Filipino", "majoring", "FIL", [
        (37, "Introduksyon sa Pag-aaral ng Wika"),
        (37, "Panimulang Linggwistika"),
        (38, "Ang Filipino sa Kurikulum ng Batayang Edukasyon"),
        (38, "Istruktura ng Wikang Filipino"),
        (39, "Pagtuturo at Pagtataya ng Makrong Kasanayang Pangwika"),
        (39, "Ugnayan ng Wika, Kultura at Lipunan"),
        (40, "Paghahanda at Ebalwasyon ng Kagamitang Panturo"),
        (40, "Introduksyon sa Pagsasalin"),
        (41, "Introduksyon sa Pananaliksik-Wika"),
        (42, "Introduksyon sa Pamamahayag"),
        (42, "Barayti at Baryasyon ng Wika"),
        (42, "Mga Natatanging Diskurso sa Wika"),
        (43, "Panitikan ng Rehiyon"),
        (43, "Kulturang Popular"),
        (43, "Sanaysay at Talumpati"),
        (44, "Panunuring Pampanitikan"),
        (44, "Maikling Kuwento at Nobelang Filipino"),
        (45, "Panulaang Filipino"),
        (45, "Dulang Filipino"),
    ]),
    ("english", "English", "majoring", "ENG", [
        (29, "Introduction to Linguistics"),
        (29, "Language, Culture, and Society"),
        (30, "Structure of English"),
        (30, "Language Programs and Policies in Multilingual Societies"),
        (30, "Children and Adolescent Literature"),
        (31, "Mythology and Folklore"),
        (31, "Survey of Literature of Selected Countries"),
        (31, "Contemporary, Popular and Emergent Literatures"),
        (32, "Teaching and Assessment of the Macroskills"),
        (32, "Teaching and Assessment of Literature"),
        (32, "Language and Literature Learning Materials Development"),
        (33, "Speech and Theatre Arts"),
        (33, "Language Education Research"),
        (33, "Literary Criticism"),
        (33, "Stylistics and Discourse Analysis"),
        (34, "Campus Journalism"),
        (34, "Technical Writing"),
        (34, "Technology in Language Education"),
        (35, "Translation and Editing of Text"),
        (35, "English for Specific Purposes"),
        (35, "Remedial Instruction and Early Intervention for Language Learning Difficulties"),
        (35, "Creative Writing"),
    ]),
    ("social-studies", "Social Studies", "majoring", "SS", [
        (21, "Foundations and Factors That Shape Contemporary Trends and Issues"),
        (21, "Geographical Places and Landscape in a Changing World"),
        (22, "Microeconomics and Economic Planning"),
        (22, "World History (Ancient, Medieval, Modern and Contemporary)"),
        (22, "Asian Studies"),
        (22, "Basic Sociological and Anthropological Concepts"),
        (23, "Comparative Government and Politics and Law-Related Studies"),
        (23, "Social Studies in the K-to-12 Curriculum"),
        (23, "Technology in Instruction"),
        (24, "Research in Social Studies"),
    ]),
    ("math", "Math", "majoring", "MATH", [
        (11, "History of Mathematics"),
        (11, "College and Advanced Algebra"),
        (11, "Trigonometry"),
        (11, "Plane and Solid Geometry"),
        (11, "Logic and Set Theory"),
        (12, "Statistics and Probability"),
        (12, "Analytic Geometry"),
        (12, "Calculus"),
        (12, "Modern Geometry, Linear and Abstract Algebra"),
        (12, "Arithmetic Number Theory and Mathematics of Investment"),
        (13, "Problem-Solving: Mathematics Investigations and Modeling"),
        (13, "Principles and Practices in Teaching Mathematics"),
        (13, "Assessment and Evaluation in Mathematics"),
        (13, "Research in the Teaching of Mathematics"),
        (13, "The Use of Technology in Mathematics Teaching"),
    ]),
    ("general-science", "General Science", "majoring", "SCI", [
        (15, "Plant and Animal Biology"),
        (15, "Genetics"),
        (15, "Cell and Molecular Biology"),
        (15, "Microbiology and Parasitology"),
        (16, "Anatomy and Physiology"),
        (16, "Inorganic Chemistry"),
        (16, "Organic Chemistry"),
        (16, "Biochemistry"),
        (16, "Classical Physics: Thermodynamics, Electricity, Magnetism, Waves and Optics"),
        (17, "Modern Physics"),
        (17, "Earth, Astronomy and Space Science"),
        (17, "Environmental Science"),
        (17, "Methods and Technology for Teaching Science"),
        (18, "Research"),
    ]),
]


def seed(apps, schema_editor):
    folder_model = apps.get_model("review", "Folder")
    topic_model = apps.get_model("review", "Topic")
    for position, (slug, name, parent, prefix, topics) in enumerate(CATALOG):
        folder_model.objects.create(slug=slug, name=name, parent_id=parent, position=position)
        for index, (page, heading) in enumerate(topics, start=1):
            topic_model.objects.create(
                code=f"{prefix}-{index:02}", folder_id=slug, name=heading, page=page,
                edition="2022 Secondary (provisional)" if prefix == "PE" else "2025 amended",
                source=SOURCE_2022 if prefix == "PE" else SOURCE_2025,
            )


class Migration(migrations.Migration):
    dependencies = [("review", "0001_initial")]
    operations = [migrations.RunPython(seed)]
